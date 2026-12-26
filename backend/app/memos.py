"""
Memos API - company-wide memo board. Brand A only (Brand B has no memo
board at all, by business rule). Visible to everyone viewing Brand A; only
admin-type users can post/delete. Read-state is tracked server-side per
username (Memo_Read_State collection) rather than the desktop app's local
JSON file, so "unread" status now syncs across devices for the same account.
"""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from firebase_admin.firestore import FieldFilter

from app.firebase import db, bucket
from app.auth import get_current_user
from app.audit import log_event
from app.file_checks import HEAD_BYTES, document_content_type, safe_filename, use_daily_quota
from app.group_keys import admin_brand_allowed
from app.pagination import paginate

router = APIRouter(prefix="/memos", tags=["memos"])

MAX_FILE_SIZE = 50 * 1024 * 1024


@router.get("")
def list_memos(
    brand: Optional[str] = Query(None),
    cursor: Optional[str] = Query(None, description="Opaque cursor from a previous response's next_cursor"),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    if brand == "Brand B":
        return {"items": [], "next_cursor": None, "has_more": False, "page_size": page_size}
    if not admin_brand_allowed(current_user, "Brand A"):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    items, next_cursor = paginate(
        db.collection("Memos"), cursor, page_size, lambda _: True, order_field="uploaded_at"
    )
    return {"items": items, "next_cursor": next_cursor, "has_more": next_cursor is not None, "page_size": page_size}


@router.get("/unread-count")
def unread_count(brand: Optional[str] = Query(None), current_user: dict = Depends(get_current_user)):
    """A cheap count() aggregation, not a full read of every memo - this is
    called on every dashboard page load (the nav badge), so it used to be
    the single most expensive query in the app: streaming the entire Memos
    collection just to count a handful of recent ones."""
    if brand == "Brand B":
        return {"unread": 0}
    if not admin_brand_allowed(current_user, "Brand A"):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    username = current_user.get("sub", "")
    state = db.collection("Memo_Read_State").document(username).get()
    last_read = state.to_dict().get("last_read_at") if state.exists else None

    query = db.collection("Memos")
    if last_read:
        query = query.where(filter=FieldFilter("uploaded_at", ">", last_read))

    result = query.count().get()
    return {"unread": int(result[0][0].value)}


@router.post("/mark-read")
def mark_read(current_user: dict = Depends(get_current_user)):
    username = current_user.get("sub", "")
    db.collection("Memo_Read_State").document(username).set({
        "last_read_at": datetime.datetime.now(datetime.timezone.utc),
    }, merge=True)
    return {"success": True}


@router.post("")
async def create_memo(
    title: str = Form(...),
    description: str = Form(""),
    file: UploadFile = File(...),
    brand: str = Form("Brand A"),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("user_type") not in ("admin", "supervisor", "super_admin"):
        raise HTTPException(status_code=403, detail="Only admins can post memos")
    if brand != "Brand A":
        raise HTTPException(status_code=403, detail="Memos are only available for Brand A")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 50MB limit")

    import tempfile
    import os as _os
    import uuid as _uuid

    filename = safe_filename(file.filename or "memo")
    content_type = document_content_type(filename, contents[:HEAD_BYTES])
    use_daily_quota(f"memos_{current_user.get('sub', 'unknown')}")
    storage_path = f"memos/{_uuid.uuid4()}_{filename}"

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=_os.path.splitext(filename)[1]) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name
        blob = bucket.blob(storage_path)
        blob.upload_from_filename(tmp_path, content_type=content_type)
        blob.make_public()
        url = blob.public_url
    finally:
        if tmp_path and _os.path.exists(tmp_path):
            _os.remove(tmp_path)

    doc_data = {
        "title": title.strip(),
        "description": description.strip(),
        "filename": filename,
        "storage_path": storage_path,
        "url": url,
        "uploaded_by": current_user.get("sub", "unknown"),
        "brand": "Brand A",
        "uploaded_at": datetime.datetime.now(datetime.timezone.utc),
    }
    _, doc_ref = db.collection("Memos").add(doc_data)

    log_event(actor=current_user.get("sub", "unknown"), action="memo_created",
              details={"title": title}, brand="Brand A")

    return {"doc_id": doc_ref.id, **doc_data}


@router.delete("/{doc_id}")
def delete_memo(doc_id: str, current_user: dict = Depends(get_current_user)):
    if current_user.get("user_type") not in ("admin", "supervisor", "super_admin"):
        raise HTTPException(status_code=403, detail="Only admins can delete memos")

    ref = db.collection("Memos").document(doc_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Memo not found")

    data = snap.to_dict() or {}
    storage_path = data.get("storage_path")
    if storage_path:
        try:
            bucket.blob(storage_path).delete()
        except Exception:
            pass
    ref.delete()

    log_event(actor=current_user.get("sub", "unknown"), action="memo_deleted",
              details={"doc_id": doc_id, "title": data.get("title")}, brand="Brand A")

    return {"success": True}
