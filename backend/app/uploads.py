"""
Uploads API - list/filter/paginate uploaded records, create new ones, delete.
Transaction-type visibility (hidden_groups, including brandb_*) is applied
the same way the Tkinter app's admin dashboard and View Uploads do: fetched
page is filtered client-side against the visible-types set, since Firestore
can't efficiently query "not in a dynamic hidden list" server-side.
"""
import datetime
import io
import re
import uuid
import zipfile
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from firebase_admin import firestore
from firebase_admin.firestore import FieldFilter

from app.firebase import db, bucket, get_signing_credentials
from app.auth import get_current_user
from app.audit import log_event
from app.file_checks import (
    HEAD_BYTES,
    IMAGE_CONTENT_TYPES,
    IMAGE_EXTENSIONS,
    PHOTO_ERROR,
    detect_image,
    extension,
    safe_filename,
    use_daily_quota,
)
from app.group_keys import (
    admin_brand_allowed,
    admin_scope_group,
    branch_in_scope,
    corps_for_group,
    is_liaison_compliance,
    normalize_group_key,
    resolve_group_key_for_request,
)
from app.limiter import limiter
from app.pagination import paginate
from app.previews import PREVIEW_CONTENT_TYPE, get_preview
from app.transaction_types import _visible_names

router = APIRouter(prefix="/uploads", tags=["uploads"])


def _user_type_allowed_for_record_actions(current_user: dict, *, allow_liaison_compliance: bool = False) -> None:
    """Raises 403 up front for account types that can never edit, delete, or
    bulk-export uploads: branch accounts, and head_office (which includes
    Liaison-Compliance - meant to be strictly read-only for branch uploads,
    but wasn't actually blocked from any of those before). download_uploads_zip
    is the one exception - Liaison-Compliance needs to pull copies of what
    it's already reviewing (e.g. a filtered set of high-risk KYC records) for
    its own compliance workflow, so it opts in via allow_liaison_compliance;
    "read-only" there means it still can't edit or delete the source record."""
    user_type = current_user.get("user_type")
    if user_type == "branch":
        raise HTTPException(status_code=403, detail="Branch accounts cannot do this")
    if user_type == "head_office":
        if allow_liaison_compliance and is_liaison_compliance(current_user):
            return
        raise HTTPException(status_code=403, detail="Head Office accounts cannot do this")
    if user_type not in ("admin", "supervisor", "super_admin"):
        raise HTTPException(status_code=403, detail="Not authorized")


def _record_in_scope(current_user: dict, data: dict) -> bool:
    """Whether a specific upload is inside the caller's group/brand scope.
    super_admin is unscoped; Liaison-Compliance has no fixed group of its
    own (it explicitly picks one per-request when browsing, same as
    list_uploads/visible-branches), so anything it already holds a doc_id
    for - necessarily surfaced via that same read-only browse first - is in
    scope; every other allowed type (admin/supervisor) is confined to their
    own group and brand, same as list_uploads already enforces when
    browsing - delete_upload and download_uploads_zip previously skipped
    this check entirely once past the user-type gate."""
    if current_user.get("user_type") in ("super_admin", "head_office"):
        return True
    scope_group = admin_scope_group(current_user)
    if not branch_in_scope(data.get("branch", ""), data.get("corporations", ""), scope_group):
        return False
    return admin_brand_allowed(current_user, data.get("brand"))


def _authorize_record_access(current_user: dict, data: dict) -> None:
    """Single-record authorization (delete_upload): both checks, one raise."""
    _user_type_allowed_for_record_actions(current_user)
    if not _record_in_scope(current_user, data):
        raise HTTPException(status_code=403, detail="This record is outside your group or brand scope")

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB, matches the desktop app's limit
SIGNED_URL_EXPIRATION_MINUTES = 15
# Browser tabs opened before the size check existed don't send `size`, and
# refusing them would stop those branches from uploading. Flip to True once
# everyone has had a few days to reload the page - until then a modified
# client can still skip the size limit by leaving `size` out.
REQUIRE_UPLOAD_SIZE = False

# Bulk zip-download guardrails - this pulls full file bytes into Cloud Run
# memory (unlike everything else in this file, which only touches Firestore
# metadata or hands out a signed URL), so it needs its own, tighter caps.
ZIP_MAX_FILES = 50
ZIP_MAX_TOTAL_BYTES = 200 * 1024 * 1024  # 200MB - stop adding files once hit, same "truncated" pattern as list_uploads

@router.get("")
def list_uploads(
    branch: Optional[str] = Query(None),
    transaction_type: Optional[str] = Query(None, description="Comma-separated to filter by multiple types"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    group: Optional[str] = Query(None),
    brand: Optional[str] = Query(None),
    search: Optional[str] = Query(None, description="Case-insensitive filename or customer name substring match"),
    corporation: Optional[str] = Query(
        None, description="With branch, filters within it. Without branch, matches every branch under this corporation"
    ),
    risk_level: Optional[str] = Query(None, description="Filter to KYC records tagged low/medium/high"),
    cursor: Optional[str] = Query(None, description="Opaque cursor from a previous response's next_cursor"),
    page_size: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    # Head Office (Liaison-Compliance) is the only account type allowed to
    # omit both - "all branches, all corporations" for its group - since it
    # always supplies group, which every other account type scopes off of
    # its own account instead.
    if current_user.get("user_type") != "head_office" and not branch and not corporation:
        raise HTTPException(status_code=400, detail="Either branch or corporation is required")

    # A branch user can only ever query their own branch - otherwise any
    # branch could read any other branch's uploads just by changing the
    # query param. An admin/supervisor is similarly confined to branches in
    # their own group - the frontend only ever offers in-scope branches,
    # but that's UI-only; this is the actual enforcement, so a group-1
    # admin can't read a group-3 branch's uploads just by passing its name.
    # Dropping branch entirely (corporation-only) broadens the same scoping
    # check from "this one branch is in my group" to "this corporation is in
    # my group" - a branch account can't use this path at all (it only has
    # the one branch to begin with).
    if current_user.get("user_type") == "branch":
        if not branch or branch != current_user.get("branch"):
            raise HTTPException(status_code=403, detail="You can only view your own branch's uploads")
    elif current_user.get("user_type") in ("admin", "supervisor"):
        if not admin_brand_allowed(current_user, brand):
            raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")
        scope_group = admin_scope_group(current_user)
        if branch:
            branch_snap = db.collection("Branches_Index").document(branch).get()
            branch_data = branch_snap.to_dict() if branch_snap.exists else {}
            if not branch_in_scope(branch, (branch_data or {}).get("corporations", []), scope_group):
                raise HTTPException(status_code=403, detail="This branch is outside your group")
        elif scope_group and corporation not in (corps_for_group(scope_group) or []):
            raise HTTPException(status_code=403, detail="This corporation is outside your group")
    elif current_user.get("user_type") == "head_office":
        # Isolated path, same reasoning as /branches/visible - only
        # Liaison-Compliance gets this, confined to the group it explicitly
        # asked for (not its own, since Head Office accounts don't have one).
        if not is_liaison_compliance(current_user):
            raise HTTPException(status_code=403, detail="Head Office accounts cannot browse branch uploads")
        if not group:
            raise HTTPException(status_code=400, detail="group is required")
        scope_group = normalize_group_key(group)
        if branch:
            branch_snap = db.collection("Branches_Index").document(branch).get()
            branch_data = branch_snap.to_dict() if branch_snap.exists else {}
            if not branch_in_scope(branch, (branch_data or {}).get("corporations", []), scope_group):
                raise HTTPException(status_code=403, detail="This branch is outside the selected group")
        elif corporation and corporation not in (corps_for_group(scope_group) or []):
            raise HTTPException(status_code=403, detail="This corporation is outside the selected group")

    group_key = resolve_group_key_for_request(current_user, explicit_group=group, explicit_brand=brand)
    visible_types = set(_visible_names(group_key))

    if branch:
        query = db.collection("Uploaded_Images").where(filter=FieldFilter("branch", "==", branch))
    elif corporation:
        query = db.collection("Uploaded_Images").where(filter=FieldFilter("corporations", "==", corporation))
    else:
        # Liaison-Compliance "all branches, all corporations" - only
        # reachable here since every other account type is required to
        # pick one above. Capped at 30 - Firestore's own "in" clause limit,
        # same pattern as transaction_type below; groups have a handful of
        # corporations in practice, nowhere near that cap.
        all_group_corporations = (corps_for_group(normalize_group_key(group)) or [])[:30]
        if not all_group_corporations:
            raise HTTPException(status_code=400, detail="No corporations configured for this group")
        query = db.collection("Uploaded_Images").where(
            filter=FieldFilter("corporations", "in", all_group_corporations)
        )
    transaction_types = (
        [t.strip() for t in transaction_type.split(",") if t.strip() and t.strip() != "All"]
        if transaction_type
        else []
    )
    if transaction_types:
        invalid = [t for t in transaction_types if t not in visible_types]
        if invalid:
            raise HTTPException(status_code=403, detail="One or more transaction types are not visible to your group")
        # Firestore indexes "in" the same way as "==" (same single-field/
        # composite indexes already in place for transaction_type), so this
        # works for both a single type and a real multi-select without any
        # new index. Capped at 30 - Firestore's own "in" clause limit, far
        # above how many transaction types actually exist.
        query = query.where(filter=FieldFilter("transaction_type", "in", transaction_types[:30]))

    # branch/corporation (+ transaction_type) are pushed to Firestore above - cheap,
    # already indexed. Hidden-group visibility, brand, date range and
    # filename search can't be (dynamic/legacy-field-fallback/substring),
    # so they run as a Python-side filter inside paginate(), which keeps
    # fetching batches rather than stopping at a hard cap - a branch with
    # years of history no longer has older records become unreachable.
    def keep(data: dict) -> bool:
        if data.get("transaction_type", "") not in visible_types:
            return False
        # Legacy records predate the brand field and were all Brand A.
        if brand and data.get("brand", "Brand A") != brand:
            return False
        if start_date and data.get("date", "") < start_date:
            return False
        if end_date and data.get("date", "") > end_date:
            return False
        if search:
            s = search.lower()
            if s not in data.get("filename", "").lower() and s not in (data.get("customer_name") or "").lower():
                return False
        if corporation and data.get("corporations", "") != corporation:
            return False
        if risk_level and data.get("risk_level") != risk_level:
            return False
        return True

    items, next_cursor = paginate(query, cursor, page_size, keep)

    return {
        "group_key": group_key,
        "items": items,
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
        "page_size": page_size,
    }


@router.get("/corporations")
def list_corporations_for_group(
    group: str = Query(...),
    current_user: dict = Depends(get_current_user),
):
    """Corporation filter options for the Branch Uploads (Liaison-Compliance)
    view - same group->corporation mapping transaction-type/branch visibility
    already use, just exposed as a plain list for the filter dropdown."""
    if current_user.get("user_type") == "head_office" and not is_liaison_compliance(current_user):
        raise HTTPException(status_code=403, detail="Head Office accounts cannot browse branch uploads")
    return corps_for_group(normalize_group_key(group)) or []


def _check_branch_authorization(current_user: dict, branch: str, corporation: str) -> None:
    # A branch user can only upload as their own branch/corporation, not an
    # arbitrary one passed in the request.
    if current_user.get("user_type") == "branch":
        if branch != current_user.get("branch"):
            raise HTTPException(status_code=403, detail="You can only upload for your own branch")
        if corporation != current_user.get("corporations"):
            raise HTTPException(status_code=403, detail="Corporation does not match your account")


@router.get("/check-duplicate-customer")
def check_duplicate_customer(
    branch: str = Query(...),
    transaction_type: str = Query(...),
    first_name: str = Query(...),
    last_name: str = Query(...),
    current_user: dict = Depends(get_current_user),
):
    """Branch-side KYC duplicate warning: before filing a new KYC record,
    the branch checks whether this customer already has one for this same
    branch + transaction type, so staff can see the existing filing and
    decide whether to continue or cancel rather than silently creating a
    second record. Scoped to the caller's own branch the same way
    list_uploads is - a branch can't probe another branch's customer list.

    Matches on first + last name only (middle name excluded) - a customer
    re-filed as "Juan Dela Cruz" vs "Juan M. Dela Cruz" vs a middle name
    left blank the first time should still be caught, rather than requiring
    an exact full-name match that a minor middle-name difference defeats."""
    if current_user.get("user_type") == "branch" and branch != current_user.get("branch"):
        raise HTTPException(status_code=403, detail="You can only check your own branch's records")

    first_normalized = first_name.strip().lower()
    last_normalized = last_name.strip().lower()
    if not first_normalized or not last_normalized:
        return {"matches": []}

    query = (
        db.collection("Uploaded_Images")
        .where(filter=FieldFilter("branch", "==", branch))
        .where(filter=FieldFilter("transaction_type", "==", transaction_type))
        .where(filter=FieldFilter("customer_first_name_normalized", "==", first_normalized))
        .where(filter=FieldFilter("customer_last_name_normalized", "==", last_normalized))
        .limit(5)
    )
    matches = []
    for doc in query.stream():
        data = doc.to_dict() or {}
        matches.append({
            "doc_id": doc.id,
            "customer_name": data.get("customer_name"),
            "image_url": data.get("image_url"),
            "filename": data.get("filename"),
            "uploaded_by": data.get("uploaded_by"),
            "date": data.get("date"),
            "risk_level": data.get("risk_level"),
        })
    return {"matches": matches}


@router.post("/signed-url")
@limiter.limit("60/minute")
def request_signed_upload_url(
    request: Request,
    payload: dict,
    current_user: dict = Depends(get_current_user),
):
    """Step 1 of 2: hand the browser a short-lived V4 signed URL so the
    file bytes go straight to Firebase Storage instead of proxying through
    Cloud Run - cheaper and much faster for large images. Requires the
    Cloud Run service account to hold roles/iam.serviceAccountTokenCreator
    on itself (needed for the IAM signBlob fallback, since Cloud Run has no
    local private key to sign with)."""
    branch = (payload.get("branch") or "").strip()
    corporation = (payload.get("corporation") or "").strip()
    filename = safe_filename(payload.get("filename") or "upload")
    content_type = payload.get("content_type") or "application/octet-stream"
    size = payload.get("size")
    date = (payload.get("date") or "").strip()

    if not branch or not date:
        raise HTTPException(status_code=400, detail="branch and date are required")
    if not _DATE_RE.match(date):
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")
    if extension(filename) not in IMAGE_EXTENSIONS or content_type not in IMAGE_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail=PHOTO_ERROR)
    if size is None:
        if REQUIRE_UPLOAD_SIZE:
            raise HTTPException(status_code=400, detail="Please refresh the page and try again")
    elif not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        raise HTTPException(status_code=400, detail="Invalid file size")
    elif size > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 50MB limit")

    _check_branch_authorization(current_user, branch, corporation)
    use_daily_quota(branch)

    # Full UUID (128 bits), not a truncated one - this path is stored as a
    # permanent public URL (see confirm_upload), so its only real
    # protection against being guessed is how much randomness it has. The
    # branch/date/timestamp prefix is already knowable to any logged-in
    # admin (visible in the audit trail), so the UUID segment has to carry
    # the actual security weight alone - matches the full UUID memos.py and
    # head_office.py already use for the same reason.
    timestamp_str = str(int(datetime.datetime.now().timestamp()))
    storage_path = f"{branch}/{date}_{timestamp_str}_{uuid.uuid4()}_{filename}"

    blob = bucket.blob(storage_path)
    signed_url = blob.generate_signed_url(
        version="v4",
        expiration=datetime.timedelta(minutes=SIGNED_URL_EXPIRATION_MINUTES),
        method="PUT",
        content_type=content_type,
        # Signed, so Storage itself refuses a file of any other size. Browsers
        # always send this header themselves.
        headers={"Content-Length": str(size)} if size else None,
        credentials=get_signing_credentials(),
    )

    return {"signed_url": signed_url, "storage_path": storage_path}


@router.post("/confirm")
@limiter.limit("30/minute")
def confirm_upload(
    request: Request,
    payload: dict,
    current_user: dict = Depends(get_current_user),
):
    """Step 2 of 2: called after the browser PUTs the file straight to
    Storage using the signed URL from /signed-url. Verifies the blob
    actually landed (and isn't oversized) before creating the Firestore
    record - a client can't invent a storage_path it was never issued a
    signed URL for, since it must live under its own branch's prefix."""
    storage_path = payload.get("storage_path")
    branch = (payload.get("branch") or "").strip()
    corporation = (payload.get("corporation") or "").strip()
    transaction_type = payload.get("transaction_type")
    date = payload.get("date")
    uploaded_by = payload.get("uploaded_by")
    brand = payload.get("brand", "Brand A")
    palawan_reference = (payload.get("palawan_reference") or "").strip()
    customer_first_name = (payload.get("customer_first_name") or "").strip()
    customer_middle_name = (payload.get("customer_middle_name") or "").strip()
    customer_last_name = (payload.get("customer_last_name") or "").strip()
    risk_level = (payload.get("risk_level") or "").strip().lower()
    customer_transaction_type = (payload.get("customer_transaction_type") or "").strip()
    filename = payload.get("filename") or "upload"
    # Shared by every photo sent in one submission, so the lotes typed for that
    # submission are counted once (see reports._lotes_per_row).
    upload_batch_id = str(payload.get("upload_batch_id") or "").strip()

    if not storage_path or not branch or not transaction_type or not date or not uploaded_by:
        raise HTTPException(status_code=400, detail="Missing required fields")
    if risk_level and risk_level not in ("low", "medium", "high"):
        raise HTTPException(status_code=400, detail="risk_level must be 'low', 'medium' or 'high'")
    if palawan_reference and not palawan_reference.isdigit():
        raise HTTPException(status_code=400, detail="Lotes must contain numbers only")
    if upload_batch_id and not _BATCH_ID_RE.match(upload_batch_id):
        raise HTTPException(status_code=400, detail="Invalid upload_batch_id")

    _check_branch_authorization(current_user, branch, corporation)

    if brand not in ("Brand A", "Brand B"):
        raise HTTPException(status_code=400, detail="brand must be 'Brand A' or 'Brand B'")

    # Server-side enforcement: the chosen transaction type must actually be
    # valid for the chosen brand - a branch can't bypass the Brand B
    # restriction by picking a type that's only meant for Brand A.
    group_key = resolve_group_key_for_request(current_user, explicit_brand=brand)
    if transaction_type not in set(_visible_names(group_key)):
        raise HTTPException(status_code=403, detail=f"'{transaction_type}' is not available under {brand}")

    # KYC Individual/Corporate records must say what actual transaction
    # (one of the brand's regular, non-KYC types) they're being filed for.
    if transaction_type.strip().upper().startswith("KYC"):
        if not customer_transaction_type:
            raise HTTPException(status_code=400, detail="customer_transaction_type is required for KYC records")
        if customer_transaction_type.strip().upper().startswith("KYC"):
            raise HTTPException(status_code=400, detail="customer_transaction_type cannot itself be a KYC type")
        if customer_transaction_type not in set(_visible_names(group_key)):
            raise HTTPException(
                status_code=403, detail=f"'{customer_transaction_type}' is not available under {brand}"
            )
    else:
        customer_transaction_type = ""

    if not storage_path.startswith(f"{branch}/"):
        raise HTTPException(status_code=400, detail="storage_path does not match branch")

    blob = bucket.blob(storage_path)
    try:
        blob.reload()
    except Exception:
        raise HTTPException(status_code=400, detail="File was not uploaded - try again")

    if blob.size and blob.size > MAX_FILE_SIZE:
        blob.delete()
        raise HTTPException(status_code=413, detail="File exceeds 50MB limit")

    # The name and content type are only claims; the first bytes are the proof.
    image_type = detect_image(blob.download_as_bytes(start=0, end=HEAD_BYTES - 1)) if blob.size else None
    if not image_type:
        # Only ever clean up a file that was just sent, never an older one a
        # caller points this endpoint at.
        age = datetime.datetime.now(datetime.timezone.utc) - blob.time_created
        if age < datetime.timedelta(hours=1):
            blob.delete()
        raise HTTPException(status_code=400, detail=PHOTO_ERROR)
    if blob.content_type != image_type:
        blob.content_type = image_type
        blob.patch()

    blob.make_public()
    url = blob.public_url

    doc_data = {
        "branch": branch,
        "corporations": corporation,
        "transaction_type": transaction_type,
        "date": date,
        "uploaded_by": uploaded_by,
        "brand": brand,
        "image_url": url,
        "storage_path": storage_path,
        "filename": filename,
        "timestamp": datetime.datetime.now(datetime.timezone.utc),
    }
    if palawan_reference:
        doc_data["palawan_reference"] = palawan_reference
    if upload_batch_id:
        doc_data["upload_batch_id"] = upload_batch_id
    if customer_first_name or customer_last_name:
        doc_data["customer_first_name"] = customer_first_name
        doc_data["customer_middle_name"] = customer_middle_name
        doc_data["customer_last_name"] = customer_last_name
        # Full name kept as a single display string (shown in lists/cards);
        # the two _normalized fields below are what check_duplicate_customer
        # actually queries on - middle name deliberately excluded from
        # matching, see that endpoint's docstring.
        doc_data["customer_name"] = " ".join(
            p for p in (customer_first_name, customer_middle_name, customer_last_name) if p
        )
        doc_data["customer_first_name_normalized"] = customer_first_name.lower()
        doc_data["customer_last_name_normalized"] = customer_last_name.lower()
    if risk_level:
        doc_data["risk_level"] = risk_level
    if customer_transaction_type:
        doc_data["customer_transaction_type"] = customer_transaction_type

    _, doc_ref = db.collection("Uploaded_Images").add(doc_data)

    db.collection("Branches_Index").document(branch).set({
        "branch": branch,
        "last_updated": datetime.datetime.now(datetime.timezone.utc),
        "corporations": firestore.ArrayUnion([corporation]) if corporation else [],
    }, merge=True)

    log_event(actor=current_user.get("sub", "unknown"), action="upload_created",
              details={"branch": branch, "transaction_type": transaction_type, "filename": filename},
              brand=brand)

    return {"doc_id": doc_ref.id, **doc_data}


@router.get("/{doc_id}/preview")
@limiter.limit("1200/minute")
def get_upload_preview(request: Request, doc_id: str, current_user: dict = Depends(get_current_user)):
    """A small copy of the photo for the grid view, so browsing doesn't
    download ten full-size photos per page. Same access rules as the zip
    download. The limit is above the default because one grid page makes ten
    of these requests, and users can share an IP."""
    _user_type_allowed_for_record_actions(current_user, allow_liaison_compliance=True)
    snap = db.collection("Uploaded_Images").document(doc_id).get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Upload not found")
    data = snap.to_dict() or {}
    if not _record_in_scope(current_user, data):
        raise HTTPException(status_code=403, detail="This record is outside your group or brand scope")

    content = get_preview(doc_id, data.get("storage_path"))
    if content is None:
        raise HTTPException(status_code=404, detail="No preview for this upload")
    return Response(
        content,
        media_type=PREVIEW_CONTENT_TYPE,
        headers={
            # A record's photo never changes, so the browser can keep its copy.
            # "private" keeps shared caches from storing it.
            "Cache-Control": "private, max-age=604800, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_BATCH_ID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")


@router.patch("/{doc_id}")
def update_upload(doc_id: str, payload: dict, current_user: dict = Depends(get_current_user)):
    # Metadata-only edit (display filename and/or the transaction date, not
    # the underlying Storage object) - group/brand scoped the same as
    # delete_upload/download_uploads_zip (this used to only block
    # branch-type accounts, letting any admin/supervisor edit ANY group's/
    # brand's upload). Either field is optional so the frontend can send
    # just the one that changed; at least one must be present.
    ref = db.collection("Uploaded_Images").document(doc_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Upload not found")

    data = snap.to_dict() or {}
    _authorize_record_access(current_user, data)

    updates: dict = {}
    changes: dict = {}

    if "filename" in payload:
        new_filename = (payload.get("filename") or "").strip()
        if not new_filename:
            raise HTTPException(status_code=400, detail="filename cannot be empty")
        if new_filename != data.get("filename"):
            changes["filename"] = {"old": data.get("filename"), "new": new_filename}
            updates["filename"] = new_filename

    if "date" in payload:
        new_date = (payload.get("date") or "").strip()
        if not _DATE_RE.match(new_date):
            raise HTTPException(status_code=400, detail="date must be in YYYY-MM-DD format")
        if new_date != data.get("date"):
            changes["date"] = {"old": data.get("date"), "new": new_date}
            updates["date"] = new_date

    if not updates:
        return {"success": True, "doc_id": doc_id, "filename": data.get("filename"), "date": data.get("date")}

    ref.update(updates)

    log_event(actor=current_user.get("sub", "unknown"), action="upload_updated",
              details={"doc_id": doc_id, "branch": data.get("branch"), "changes": changes})

    return {
        "success": True,
        "doc_id": doc_id,
        "filename": updates.get("filename", data.get("filename")),
        "date": updates.get("date", data.get("date")),
    }


COMPLIANCE_TAGS = [
    "Graylisted",
    "Blacklisted",
    "BSP Circular Letter",
    "Child Pornography",
    "Entity with Notice",
    "Human Trafficking",
    "Limit on Amount",
    "Limit on Transaction Count",
    "Scammer",
    "SEC Advisory",
    "SEC Alert",
    "Sexual Exploitation",
    "Terrorism",
    "Flagged Entities",
    "Whitelisted",
    "Politically Exposed Person",
]


@router.patch("/{doc_id}/compliance-tags")
def update_compliance_tags(doc_id: str, payload: dict, current_user: dict = Depends(get_current_user)):
    """Liaison-Compliance-only watchlist tagging for KYC records - separate
    from the branch's own risk_level tag, and from update_upload above
    (that one's gated to admin-type accounts; this one is gated the other
    way, to exactly the one Head Office role that's allowed to browse
    branch uploads at all)."""
    if current_user.get("user_type") != "head_office" or not is_liaison_compliance(current_user):
        raise HTTPException(status_code=403, detail="Only Liaison-Compliance can tag customers")

    ref = db.collection("Uploaded_Images").document(doc_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Upload not found")
    data = snap.to_dict() or {}

    if not data.get("transaction_type", "").strip().upper().startswith("KYC"):
        raise HTTPException(status_code=400, detail="Compliance tags only apply to KYC records")

    tags = payload.get("tags")
    if not isinstance(tags, list) or any(t not in COMPLIANCE_TAGS for t in tags):
        raise HTTPException(status_code=400, detail=f"tags must be a subset of {COMPLIANCE_TAGS}")

    ref.update({"compliance_tags": tags})
    log_event(actor=current_user.get("sub", "unknown"), action="compliance_tags_updated",
              details={"doc_id": doc_id, "branch": data.get("branch"), "filename": data.get("filename"), "tags": tags})
    return {"success": True, "doc_id": doc_id, "compliance_tags": tags}


@router.post("/download-zip")
@limiter.limit("10/minute")
def download_uploads_zip(request: Request, payload: dict, current_user: dict = Depends(get_current_user)):
    _user_type_allowed_for_record_actions(current_user, allow_liaison_compliance=True)

    doc_ids = payload.get("doc_ids")
    if not doc_ids or not isinstance(doc_ids, list):
        raise HTTPException(status_code=400, detail="doc_ids is required")
    if len(doc_ids) > ZIP_MAX_FILES:
        raise HTTPException(status_code=400, detail=f"Select at most {ZIP_MAX_FILES} files at a time")

    buffer = io.BytesIO()
    used_names: set[str] = set()
    total_bytes = 0
    included = 0

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for doc_id in doc_ids:
            if total_bytes >= ZIP_MAX_TOTAL_BYTES:
                break
            snap = db.collection("Uploaded_Images").document(doc_id).get()
            if not snap.exists:
                continue
            data = snap.to_dict() or {}
            if not _record_in_scope(current_user, data):
                continue
            storage_path = data.get("storage_path")
            filename = data.get("filename") or f"{doc_id}.jpg"
            if not storage_path:
                continue
            try:
                content = bucket.blob(storage_path).download_as_bytes()
            except Exception:
                continue

            name = filename
            n = 1
            while name in used_names:
                stem, dot, ext = filename.rpartition(".")
                name = f"{stem or filename} ({n}){dot}{ext}" if dot else f"{filename} ({n})"
                n += 1
            used_names.add(name)

            zf.writestr(name, content)
            total_bytes += len(content)
            included += 1

    zip_bytes = buffer.getvalue()

    log_event(actor=current_user.get("sub", "unknown"), action="uploads_bulk_downloaded",
              details={"requested": len(doc_ids), "included": included})

    return StreamingResponse(
        io.BytesIO(zip_bytes),
        media_type="application/zip",
        headers={
            "Content-Disposition": "attachment; filename=uploads.zip",
            # The zip is fully built in memory above (not actually streamed
            # incrementally), so its size is already known - set explicitly
            # since StreamingResponse doesn't add it on its own, and the
            # frontend needs it to show a determinate download progress bar.
            "Content-Length": str(len(zip_bytes)),
        },
    )


# No direct-delete endpoint here on purpose: every upload deletion must go
# through the branch delete-request pipeline (branch requests -> admin
# reviews -> supervisor approves) in delete_requests.py, so there's always
# a reason, a reviewer, and a final approver on record - see
# delete_requests.decide_delete_request, the only place an Uploaded_Images
# doc actually gets deleted now.
