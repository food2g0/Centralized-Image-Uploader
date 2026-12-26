"""
Delete Requests API - a branch can't delete its own uploads outright (see
uploads.py's _user_type_allowed_for_record_actions), so this is how a
mis-uploaded image actually gets removed, in three steps:

  1. The branch files a request with a reason (create_delete_request).
  2. An admin (or supervisor/super_admin) reviews the image and reason,
     then either forwards it ("reviewed") or rejects it outright
     (review_delete_request). An admin can review/reject but cannot
     trigger the actual delete.
  3. Once "reviewed", a supervisor (or super_admin) makes the final call -
     approve (performs the real delete) or reject (decide_delete_request).
     A plain admin account cannot act on a "reviewed" request.
"""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from firebase_admin.firestore import FieldFilter

from app.firebase import db, bucket
from app.auth import get_current_user, require_admin, require_delete_reviewer, require_supervisor
from app.audit import log_event
from app.deleted_uploads import record_deletion
from app.group_keys import admin_brand_allowed, admin_scope_group, branch_in_scope
from app.pagination import paginate
from app.previews import delete_preview

router = APIRouter(prefix="/delete-requests", tags=["delete-requests"])

VALID_STATUSES = {"pending", "reviewed", "approved", "rejected"}


def _in_scope(current_user: dict, data: dict) -> bool:
    """Same group/brand scoping uploads.py's _record_in_scope applies to the
    upload itself - the request doc carries its own copy of branch/
    corporations/brand (captured at request time) so this never has to
    re-fetch the (possibly since-deleted) upload just to check scope."""
    if current_user.get("user_type") == "super_admin":
        return True
    scope_group = admin_scope_group(current_user)
    if not branch_in_scope(data.get("branch", ""), data.get("corporations", ""), scope_group):
        return False
    return admin_brand_allowed(current_user, data.get("brand"))


@router.post("")
def create_delete_request(payload: dict, current_user: dict = Depends(get_current_user)):
    if current_user.get("user_type") != "branch":
        raise HTTPException(status_code=403, detail="Only branch accounts can request a delete")

    upload_doc_id = (payload.get("doc_id") or "").strip()
    reason = (payload.get("reason") or "").strip()
    if not upload_doc_id or not reason:
        raise HTTPException(status_code=400, detail="doc_id and reason are required")
    if len(reason) > 500:
        raise HTTPException(status_code=400, detail="Reason is too long (500 characters max)")

    upload_ref = db.collection("Uploaded_Images").document(upload_doc_id)
    upload_snap = upload_ref.get()
    if not upload_snap.exists:
        raise HTTPException(status_code=404, detail="Upload not found")
    upload = upload_snap.to_dict() or {}

    # A branch account is one shared login per branch (not per employee -
    # same as RMS/ORS elsewhere), so this is scoped to "any upload filed
    # under my branch", not "only uploads I personally submitted".
    if upload.get("branch") != current_user.get("branch"):
        raise HTTPException(status_code=403, detail="You can only request deletion of your own branch's uploads")

    existing = (
        db.collection("Delete_Requests")
        .where(filter=FieldFilter("upload_doc_id", "==", upload_doc_id))
        .where(filter=FieldFilter("status", "in", ["pending", "reviewed"]))
        .limit(1)
        .get()
    )
    if existing:
        raise HTTPException(status_code=409, detail="A delete request is already pending for this upload")

    doc_data = {
        "upload_doc_id": upload_doc_id,
        "branch": upload.get("branch"),
        "corporations": upload.get("corporations"),
        "brand": upload.get("brand", "Brand A"),
        "transaction_type": upload.get("transaction_type"),
        "filename": upload.get("filename"),
        "image_url": upload.get("image_url"),
        "upload_date": upload.get("date"),
        "uploaded_by": upload.get("uploaded_by"),
        "customer_name": upload.get("customer_name"),
        "risk_level": upload.get("risk_level"),
        "compliance_tags": upload.get("compliance_tags"),
        "requested_by": current_user.get("sub", "unknown"),
        "reason": reason,
        "status": "pending",
        "requested_at": datetime.datetime.now(datetime.timezone.utc),
        "reviewed_by": None,
        "reviewed_at": None,
        "review_note": None,
        "decided_by": None,
        "decided_at": None,
        "decision_note": None,
    }
    _, doc_ref = db.collection("Delete_Requests").add(doc_data)

    log_event(
        actor=current_user.get("sub", "unknown"),
        action="upload_delete_requested",
        details={"doc_id": upload_doc_id, "branch": upload.get("branch"), "reason": reason},
        brand=upload.get("brand"),
    )

    return {"request_id": doc_ref.id, **doc_data}


@router.get("/mine")
def list_my_delete_requests(
    cursor: Optional[str] = Query(None, description="Opaque cursor from a previous response's next_cursor"),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("user_type") != "branch":
        raise HTTPException(status_code=403, detail="Only branch accounts can view their own delete requests")

    query = db.collection("Delete_Requests").where(filter=FieldFilter("branch", "==", current_user.get("branch")))
    items, next_cursor = paginate(query, cursor, page_size, lambda data: True, order_field="requested_at")
    for item in items:
        item["request_id"] = item.pop("doc_id")

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
        "page_size": page_size,
    }


@router.get("")
def list_delete_requests(
    brand: Optional[str] = Query(None),
    status: str = Query("pending"),
    transaction_type: Optional[str] = Query(None, description="Comma-separated to filter by multiple types"),
    search: Optional[str] = Query(None, description="Case-insensitive filename or KYC customer name substring match"),
    cursor: Optional[str] = Query(None, description="Opaque cursor from a previous response's next_cursor"),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(require_admin),
):
    """Cursor-paginated like /uploads - status is pushed to Firestore (a
    real equality filter, not a post-filter) whenever it's not "all";
    brand/scope/transaction_type/search stay Python-side but paginate()
    keeps scanning batches instead of stopping at a hard cap, so nothing
    becomes unreachable as history (especially approved/rejected/all)
    grows."""
    if status not in VALID_STATUSES and status != "all":
        raise HTTPException(status_code=400, detail="Invalid status filter")
    if brand and not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    transaction_types = (
        [t.strip() for t in transaction_type.split(",") if t.strip() and t.strip() != "All"]
        if transaction_type
        else []
    )

    query = db.collection("Delete_Requests")
    if status != "all":
        query = query.where(filter=FieldFilter("status", "==", status))

    def keep(data: dict) -> bool:
        # A plain supervisor only finalizes requests an admin has already
        # reviewed - they're not part of the review step, so a pending
        # request (whichever filter tab surfaces it, including "all")
        # shouldn't appear in their list at all. super_admin can do both
        # steps and still sees everything.
        if current_user.get("user_type") == "supervisor" and data.get("status") == "pending":
            return False
        if brand and data.get("brand", "Brand A") != brand:
            return False
        if transaction_types and data.get("transaction_type") not in transaction_types:
            return False
        if search:
            s = search.lower()
            if s not in (data.get("filename") or "").lower() and s not in (data.get("customer_name") or "").lower():
                return False
        return _in_scope(current_user, data)

    items, next_cursor = paginate(query, cursor, page_size, keep, order_field="requested_at")
    for item in items:
        item["request_id"] = item.pop("doc_id")

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
        "page_size": page_size,
    }


@router.get("/pending-count")
def pending_delete_request_count(current_user: dict = Depends(require_admin)):
    """Powers the sidebar nav badge - deliberately NOT paginated, unlike
    the list endpoints above: it needs a true total, not one page's worth,
    and pending volume is naturally small (admins work through these, they
    don't pile up for months the way approved/rejected history can), so
    reading all of them in full stays cheap. Not filtered by brand (same
    as before) - this should flag a pending request from either brand.

    Counts whichever status is actually actionable by this account: a
    plain supervisor never reviews, so "pending" would always show as a
    non-zero count they can't do anything about - they get "reviewed"
    (awaiting their finalize) instead. admin/super_admin keep "pending"."""
    status_to_count = "reviewed" if current_user.get("user_type") == "supervisor" else "pending"
    docs = (
        db.collection("Delete_Requests")
        .where(filter=FieldFilter("status", "==", status_to_count))
        .stream()
    )
    count = sum(1 for d in docs if _in_scope(current_user, d.to_dict() or {}))
    return {"count": count}


@router.post("/{request_id}/review")
def review_delete_request(request_id: str, payload: dict, current_user: dict = Depends(require_delete_reviewer)):
    """Step 2: an admin (or super_admin - NOT supervisor, see
    require_delete_reviewer) checks the image and reason. approve=true
    forwards the request to "reviewed" for a supervisor to finalize;
    approve=false rejects it outright here - no delete happens either way
    in this step."""
    ref = db.collection("Delete_Requests").document(request_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Delete request not found")

    data = snap.to_dict() or {}
    if data.get("status") != "pending":
        raise HTTPException(status_code=409, detail="This request has already been reviewed")
    if not _in_scope(current_user, data):
        raise HTTPException(status_code=403, detail="This request is outside your group or brand scope")

    proceed = bool(payload.get("approve"))
    note = (payload.get("note") or "").strip() or None
    actor = current_user.get("sub", "unknown")
    now = datetime.datetime.now(datetime.timezone.utc)

    update = {"status": "reviewed" if proceed else "rejected", "reviewed_by": actor, "reviewed_at": now, "review_note": note}
    if not proceed:
        update.update({"decided_by": actor, "decided_at": now, "decision_note": note})
    ref.update(update)

    log_event(
        actor=actor,
        action="upload_delete_reviewed" if proceed else "upload_delete_rejected",
        details={"request_id": request_id, "doc_id": data.get("upload_doc_id"), "branch": data.get("branch"), "note": note},
        brand=data.get("brand"),
    )

    return {"success": True, "request_id": request_id, "status": update["status"]}


@router.post("/{request_id}/decide")
def decide_delete_request(request_id: str, payload: dict, current_user: dict = Depends(require_supervisor)):
    """Step 3 (final): only a supervisor or super_admin can reach this, and
    only once an admin has already moved the request to "reviewed" -
    approve performs the real delete."""
    ref = db.collection("Delete_Requests").document(request_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Delete request not found")

    data = snap.to_dict() or {}
    if data.get("status") == "pending":
        raise HTTPException(status_code=409, detail="This request must be reviewed by an admin first")
    if data.get("status") != "reviewed":
        raise HTTPException(status_code=409, detail="This request has already been decided")
    if not _in_scope(current_user, data):
        raise HTTPException(status_code=403, detail="This request is outside your group or brand scope")

    approve = bool(payload.get("approve"))
    note = (payload.get("note") or "").strip() or None

    if approve:
        upload_doc_id = data.get("upload_doc_id")
        upload_ref = db.collection("Uploaded_Images").document(upload_doc_id)
        upload_snap = upload_ref.get()
        if upload_snap.exists:
            upload = upload_snap.to_dict() or {}
            storage_path = upload.get("storage_path")
            if storage_path:
                try:
                    bucket.blob(storage_path).delete()
                except Exception:
                    pass  # file already gone or never existed - don't block the record delete
            delete_preview(upload_doc_id)
            upload_ref.delete()
            record_deletion(
                upload_doc_id, upload,
                actor=current_user.get("sub", "unknown"),
                reason=data.get("reason"),
                source="delete_request",
            )

    ref.update({
        "status": "approved" if approve else "rejected",
        "decided_by": current_user.get("sub", "unknown"),
        "decided_at": datetime.datetime.now(datetime.timezone.utc),
        "decision_note": note,
    })

    log_event(
        actor=current_user.get("sub", "unknown"),
        action="upload_delete_approved" if approve else "upload_delete_rejected",
        details={"request_id": request_id, "doc_id": data.get("upload_doc_id"), "branch": data.get("branch"), "note": note},
        brand=data.get("brand"),
    )

    return {"success": True, "request_id": request_id, "status": "approved" if approve else "rejected"}
