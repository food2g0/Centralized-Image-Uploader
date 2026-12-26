"""
Cash Management API - the NDA role's own upload/view feature, mirroring
the Tkinter desktop app's cashmanagement.py (a fully separate popup app,
not the generic Head Office uploader - login_gui.py routes role=="nda"
straight to it instead of the regular Head Office dashboard). Reads/writes
the SAME Firestore collection (cash_management_uploads) and Storage prefix
("Cash Management/") that app already uses, so existing documents stay
visible and nothing has to migrate - this is the web port of that exact
feature, not a new one.
"""
import datetime
import os
import tempfile
import uuid
from typing import Optional
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File, Form

from app.firebase import db, bucket
from app.auth import get_current_user
from app.audit import log_event
from app.file_checks import HEAD_BYTES, document_content_type, safe_filename, use_daily_quota
from app.department_config import CORPORATIONS
from app.limiter import limiter
from app.pagination import paginate

router = APIRouter(prefix="/cash-management", tags=["cash-management"])

# Matches the desktop app's own MAX_FILE_SIZE, capped further by this
# backend's global request-body limit (main.py's MAX_BODY_SIZE, 55MB) -
# the same real ceiling head_office.py's upload route already lives under.
MAX_FILE_SIZE = 50 * 1024 * 1024

CASH_MANAGEMENT_TRANSACTIONS = ["Daily Bank Statement"]
CASH_MANAGEMENT_SUB_CATEGORIES = {
    "Daily Bank Statement": ["BDO", "BPI", "UNION BANK"],
}

COLLECTION = "cash_management_uploads"
STORAGE_PREFIX = "Cash Management"


def _require_nda(current_user: dict) -> None:
    if current_user.get("user_type") != "nda":
        raise HTTPException(status_code=403, detail="Not authorized")


@router.get("/config")
def get_config(current_user: dict = Depends(get_current_user)):
    _require_nda(current_user)
    return {
        "transactions": CASH_MANAGEMENT_TRANSACTIONS,
        "sub_categories": CASH_MANAGEMENT_SUB_CATEGORIES,
    }


@router.get("/corporations")
def list_corporations(current_user: dict = Depends(get_current_user)):
    _require_nda(current_user)
    return CORPORATIONS


@router.post("/uploads")
@limiter.limit("30/minute")
async def create_cash_management_upload(
    request: Request,
    corporation: str = Form(...),
    transaction_type: str = Form(...),
    sub_category: Optional[str] = Form(None),
    uploaded_by: str = Form(...),
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    _require_nda(current_user)

    corporation = corporation.strip()
    if corporation not in CORPORATIONS:
        raise HTTPException(status_code=400, detail="Unrecognized corporation")

    if transaction_type not in CASH_MANAGEMENT_TRANSACTIONS:
        raise HTTPException(status_code=400, detail=f"Invalid transaction type '{transaction_type}'")

    allowed_sub = CASH_MANAGEMENT_SUB_CATEGORIES.get(transaction_type)
    if allowed_sub:
        if not sub_category or sub_category not in allowed_sub:
            raise HTTPException(status_code=400, detail=f"Please select a {transaction_type} type")
    else:
        sub_category = None

    if not uploaded_by.strip():
        raise HTTPException(status_code=400, detail="uploaded_by is required")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 50MB limit")

    filename = safe_filename(file.filename or "upload")
    content_type = document_content_type(filename, contents[:HEAD_BYTES])
    use_daily_quota(f"cash_management_{current_user.get('sub', 'unknown')}")
    display_type = f"{transaction_type} - {sub_category}" if sub_category else transaction_type
    storage_path = f"{STORAGE_PREFIX}/{uuid.uuid4()}_{filename}"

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
        "department": "Cash Management",
        "transaction_type": display_type,
        "uploaded_by": uploaded_by.strip(),
        "file_name": filename,
        "file_url": url,
        "file_size": len(contents),
        # Not written by the desktop app (it only ever stores file_url and
        # re-derives the path from it when deleting - see
        # delete_cash_management_upload's fallback below), but recording it
        # on every web-created doc makes deletes here simpler and more
        # reliable going forward.
        "storage_path": storage_path,
        "upload_date": now.strftime("%Y-%m-%d"),
        "upload_batch": int(now.timestamp()),
        "user_role": "NDA",
        "timestamp": now,
    }
    _, doc_ref = db.collection(COLLECTION).add(doc_data)

    log_event(actor=current_user.get("sub", "unknown"), action="cash_management_upload_created",
              details={"corporation": corporation, "transaction_type": display_type, "filename": filename})

    return {"doc_id": doc_ref.id, **doc_data}


@router.get("/uploads")
def list_cash_management_uploads(
    corporation: Optional[str] = Query(None),
    transaction_type: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    search: Optional[str] = Query(None, description="Case-insensitive match on filename or uploaded_by"),
    cursor: Optional[str] = Query(None, description="Opaque cursor from a previous response's next_cursor"),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """All filtering runs Python-side (post_filter), not pushed to
    Firestore - this collection is small (one NDA-scoped feature, not
    branch-wide), so a plain collection scan ordered by timestamp avoids
    needing a new composite index for every filter combination, the same
    tradeoff branches.py's _get_all_branches already makes."""
    _require_nda(current_user)

    search_lower = (search or "").strip().lower()

    def keep(data: dict) -> bool:
        if corporation and corporation != "All" and data.get("corporation") != corporation:
            return False
        if transaction_type and transaction_type != "All":
            stored = str(data.get("transaction_type", ""))
            if stored != transaction_type and not stored.startswith(f"{transaction_type} - "):
                return False
        if start_date and data.get("upload_date", "") < start_date:
            return False
        if end_date and data.get("upload_date", "") > end_date:
            return False
        if search_lower and not any(
            search_lower in str(data.get(f, "")).lower() for f in ("file_name", "uploaded_by")
        ):
            return False
        return True

    items, next_cursor = paginate(db.collection(COLLECTION), cursor, page_size, keep)

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
        "page_size": page_size,
    }


@router.delete("/uploads/{doc_id}")
def delete_cash_management_upload(doc_id: str, current_user: dict = Depends(get_current_user)):
    _require_nda(current_user)

    ref = db.collection(COLLECTION).document(doc_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Document not found")
    data = snap.to_dict() or {}

    storage_path = data.get("storage_path")
    if not storage_path:
        # A legacy desktop-app-created record never had storage_path
        # written - re-derive it from the public URL the same way
        # cashmanagement.py's own delete_document() does.
        file_url = data.get("file_url", "")
        if "/o/" in file_url:
            try:
                start = file_url.index("/o/") + 3
                end = file_url.find("?", start)
                raw = file_url[start:end] if end != -1 else file_url[start:]
                storage_path = unquote(raw)
            except ValueError:
                storage_path = None

    if storage_path:
        try:
            bucket.blob(storage_path).delete()
        except Exception:
            pass  # file already gone or never existed - don't block the record delete

    ref.delete()

    log_event(actor=current_user.get("sub", "unknown"), action="cash_management_upload_deleted",
              details={"doc_id": doc_id, "file_name": data.get("file_name")})

    return {"success": True}
