"""
Head Office API - the document upload form for Head Office department
accounts (Accounting, HR, Cash Management, Liaison-Compliance, etc.),
mirroring the Tkinter app's head_office_dashboard.py. Unlike the
branch/admin upload pipeline, this writes to its own Firestore collection
(Head_Office_Uploads) and the transaction-type choices are driven entirely
by the logged-in account's own `department` field, not a brand/group.
"""
import datetime
import os
import tempfile
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File, Form

from app.firebase import db, bucket
from app.auth import get_current_user
from app.audit import log_event
from app.file_checks import HEAD_BYTES, document_content_type, safe_filename, use_daily_quota
from app.department_config import CORPORATIONS, DEPARTMENT_CONFIG
from app.limiter import limiter
from app.pagination import paginate

router = APIRouter(prefix="/head-office", tags=["head-office"])

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB - matches the rest of this backend's limit (Tkinter allows 100MB/file)

# The Tkinter desktop app (head_office_dashboard.py/head_office_popup.py)
# writes to this exact lowercase collection name - it's the single real
# source of truth (14,960+ historical filings as of writing this). This
# used to be hardcoded here as "Head_Office_Uploads" (capitalized), a
# DIFFERENT, always-empty collection that silently diverged from Tkinter's
# data - fixed so the web app reads/writes the same collection Tkinter
# does, instead of forking record-keeping across two apps.
COLLECTION = "head_office_uploads"


def _require_head_office(current_user: dict) -> str:
    """Returns the account's department, or 403s if this isn't a Head
    Office account or its department isn't a recognized one."""
    if current_user.get("user_type") != "head_office":
        raise HTTPException(status_code=403, detail="Head Office access required")
    department = current_user.get("department") or ""
    if department not in DEPARTMENT_CONFIG:
        raise HTTPException(status_code=400, detail=f"Unrecognized department '{department}' - contact your admin")
    return department


@router.get("/config")
def get_department_config(current_user: dict = Depends(get_current_user)):
    department = _require_head_office(current_user)
    cfg = DEPARTMENT_CONFIG[department]
    return {
        "department": department,
        "icon": cfg.get("icon", ""),
        "transactions": cfg.get("transactions", []),
        "sub_categories": cfg.get("sub_categories", {}),
    }


@router.get("/corporations")
def list_corporations(current_user: dict = Depends(get_current_user)):
    _require_head_office(current_user)
    return CORPORATIONS


@router.post("/uploads")
@limiter.limit("30/minute")
async def create_head_office_upload(
    request: Request,
    corporation: str = Form(...),
    transaction_type: str = Form(...),
    sub_category: Optional[str] = Form(None),
    uploaded_by: str = Form(...),
    brand: str = Form("Brand A"),
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    department = _require_head_office(current_user)
    cfg = DEPARTMENT_CONFIG[department]

    if brand not in ("Brand A", "Brand B"):
        raise HTTPException(status_code=400, detail="brand must be 'Brand A' or 'Brand B'")

    corporation = corporation.strip()
    if corporation not in CORPORATIONS:
        raise HTTPException(status_code=400, detail="Unrecognized corporation")

    if transaction_type not in cfg.get("transactions", []):
        raise HTTPException(status_code=403, detail=f"'{transaction_type}' is not valid for {department}")

    allowed_sub = cfg.get("sub_categories", {}).get(transaction_type)
    if allowed_sub:
        if not sub_category or sub_category not in allowed_sub:
            raise HTTPException(status_code=400, detail=f"A valid sub-category is required for '{transaction_type}'")
    else:
        sub_category = None

    if not uploaded_by.strip():
        raise HTTPException(status_code=400, detail="uploaded_by is required")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 50MB limit")

    filename = safe_filename(file.filename or "upload")
    content_type = document_content_type(filename, contents[:HEAD_BYTES])
    use_daily_quota(f"head_office_{current_user.get('sub', 'unknown')}")
    display_type = f"{transaction_type} - {sub_category}" if sub_category else transaction_type
    storage_path = f"head_office/{department}/{uuid.uuid4()}_{filename}"

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(filename)[1]) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name
        blob = bucket.blob(storage_path)
        blob.upload_from_filename(tmp_path, content_type=content_type)
        blob.make_public()
        url = blob.public_url
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)

    now = datetime.datetime.now(datetime.timezone.utc)
    doc_data = {
        "corporation": corporation,
        "department": department,
        "transaction_type": display_type,
        "uploaded_by": uploaded_by.strip(),
        "brand": brand,
        # Both spellings: "filename" is what this API has always returned,
        # "file_name" is the field Tkinter's own uploads use - writing both
        # keeps a doc readable by either app regardless of which one made it.
        "filename": filename,
        "file_name": filename,
        "storage_path": storage_path,
        "file_url": url,
        "file_size": len(contents),
        "upload_date": now.strftime("%Y-%m-%d"),
        "timestamp": now,
    }
    _, doc_ref = db.collection(COLLECTION).add(doc_data)

    log_event(actor=current_user.get("sub", "unknown"), action="head_office_upload_created",
              details={"department": department, "transaction_type": display_type, "filename": filename})

    return {"doc_id": doc_ref.id, **doc_data}


@router.get("/departments")
def list_departments(current_user: dict = Depends(get_current_user)):
    """Department names for the admin-side filter dropdown - not the full
    per-department config (that's /config, scoped to the caller's own
    department as a Head Office account)."""
    if current_user.get("user_type") not in ("admin", "supervisor", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return sorted(DEPARTMENT_CONFIG.keys())


@router.get("/department-config")
def get_all_department_configs(current_user: dict = Depends(get_current_user)):
    """Transaction types per department, for the admin-side Transaction Type
    filter dropdown (cascades off whichever department is selected, or the
    union of all of them when "All Departments" is selected)."""
    if current_user.get("user_type") not in ("admin", "supervisor", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return {dept: {"transactions": cfg.get("transactions", [])} for dept, cfg in DEPARTMENT_CONFIG.items()}


@router.get("/uploads")
def list_head_office_uploads(
    department: Optional[str] = Query(None),
    transaction_type: Optional[str] = Query(None),
    brand: Optional[str] = Query(None),
    search: Optional[str] = Query(None, description="Case-insensitive match on filename, corporation or uploaded_by"),
    cursor: Optional[str] = Query(None, description="Opaque cursor from a previous response's next_cursor"),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """Browse Head Office's filed documents - not scoped by RMS's branch
    group system (department/corporation is a separate vocabulary from
    group1/2/3), so any admin-type account can see all of it. Brand is
    optional and Python-filtered (not pushed to Firestore, to avoid needing
    a new composite index for every department+brand combination) - a
    record with no brand field predates Brand B support and is treated as
    Brand A, same convention list_uploads uses for legacy Uploaded_Images
    records. Cursor-paginated like /uploads: department is pushed to
    Firestore, search/brand stay Python-side but paginate() keeps scanning
    batches instead of stopping at a hard cap, so older filings stay
    reachable.

    A head_office account gets a "My Uploads" view of this same endpoint:
    pinned to their own account's department (ignoring whatever `department`
    they passed, so they can't widen it to another department) rather than
    the admin-side "browse everything" access below."""
    user_type = current_user.get("user_type")
    if user_type == "head_office":
        department = current_user.get("department")
    elif user_type not in ("admin", "supervisor", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")

    query = db.collection(COLLECTION)
    if department:
        query = query.where("department", "==", department)

    search_lower = (search or "").strip().lower()

    def keep(data: dict) -> bool:
        if brand and data.get("brand", "Brand A") != brand:
            return False
        if transaction_type:
            # Stored value is "TransactionType" or "TransactionType - SubCategory"
            # (see create_head_office_upload's display_type) - match the base
            # type as a prefix so sub-categorized filings still match.
            stored = str(data.get("transaction_type", ""))
            if stored != transaction_type and not stored.startswith(f"{transaction_type} - "):
                return False
        if not search_lower:
            return True
        return any(
            search_lower in str(data.get(f, "")).lower()
            for f in ("filename", "file_name", "corporation", "uploaded_by")
        )

    items, next_cursor = paginate(query, cursor, page_size, keep)

    # Tkinter's own uploads only ever set "file_name", not "filename" - the
    # web UI expects "filename", so normalize it here rather than forcing
    # every historical document to be rewritten.
    for item in items:
        if not item.get("filename") and item.get("file_name"):
            item["filename"] = item["file_name"]

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
        "page_size": page_size,
    }
