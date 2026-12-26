"""
Deleted Uploads - when an upload record is removed (either directly by an
admin/supervisor, or via an approved branch Delete Request), its metadata is
snapshotted here before the Uploaded_Images doc is gone for good. This is a
data trail for "what transaction was deleted, by whom, and why" - not a
recovery mechanism for the file itself, so image_url/storage_path are
deliberately dropped from the snapshot.
"""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.firebase import db
from app.auth import require_admin
from app.audit import _admin_display_names
from app.group_keys import admin_brand_allowed, admin_scope_group, branch_in_scope
from app.pagination import paginate

_MANILA_OFFSET = datetime.timedelta(hours=8)

router = APIRouter(prefix="/deleted-uploads", tags=["deleted-uploads"])

# Copied from the original Uploaded_Images doc into the snapshot. Deliberately
# excludes image_url/storage_path - the image itself isn't kept around.
_SNAPSHOT_FIELDS = [
    "branch", "corporations", "brand", "transaction_type", "filename",
    "date", "uploaded_by", "palawan_reference", "customer_name",
    "customer_transaction_type", "risk_level", "compliance_tags",
]


def record_deletion(
    original_doc_id: str,
    data: dict,
    actor: str,
    reason: Optional[str] = None,
    source: str = "direct",
) -> None:
    """Called from uploads.delete_upload (source="direct") and
    delete_requests.decide_delete_request's approve path
    (source="delete_request", reason=the branch's stated reason) - the only
    two places an Uploaded_Images doc actually gets deleted."""
    snapshot = {field: data.get(field) for field in _SNAPSHOT_FIELDS if field in data}
    snapshot.update({
        "original_doc_id": original_doc_id,
        "original_timestamp": data.get("timestamp"),
        "deleted_by": actor,
        "deleted_at": datetime.datetime.now(datetime.timezone.utc),
        "deletion_reason": reason,
        "deletion_source": source,
    })
    db.collection("Deleted_Uploads").add(snapshot)


def _in_scope(current_user: dict, data: dict) -> bool:
    """Same group/brand scoping as uploads.py's _record_in_scope - a deleted
    record is only visible to admins whose group/brand it falls under."""
    if current_user.get("user_type") == "super_admin":
        return True
    scope_group = admin_scope_group(current_user)
    if not branch_in_scope(data.get("branch", ""), data.get("corporations", ""), scope_group):
        return False
    return admin_brand_allowed(current_user, data.get("brand"))


@router.get("")
def list_deleted_uploads(
    brand: Optional[str] = Query(None),
    branch: Optional[str] = Query(None),
    corporation: Optional[str] = Query(None),
    transaction_type: Optional[str] = Query(None, description="Comma-separated to filter by multiple types"),
    search: Optional[str] = Query(None, description="Case-insensitive filename or customer name substring match"),
    start_date: Optional[str] = Query(None, description="Deletion date range (when it was deleted), not the original transaction date"),
    end_date: Optional[str] = Query(None),
    cursor: Optional[str] = Query(None, description="Opaque cursor from a previous response's next_cursor"),
    page_size: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(require_admin),
):
    if brand and not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    transaction_types = (
        [t.strip() for t in transaction_type.split(",") if t.strip() and t.strip() != "All"]
        if transaction_type
        else []
    )

    def keep(data: dict) -> bool:
        if not _in_scope(current_user, data):
            return False
        if brand and data.get("brand", "Brand A") != brand:
            return False
        if branch and data.get("branch") != branch:
            return False
        if corporation and data.get("corporations") != corporation:
            return False
        if transaction_types and data.get("transaction_type") not in transaction_types:
            return False
        if search:
            s = search.lower()
            if s not in (data.get("filename") or "").lower() and s not in (data.get("customer_name") or "").lower():
                return False
        if start_date or end_date:
            deleted_at = data.get("deleted_at")
            # Stored in UTC; the filter means the Philippine calendar day.
            deleted_date = (deleted_at + _MANILA_OFFSET).date().isoformat() if deleted_at else ""
            if start_date and deleted_date < start_date:
                return False
            if end_date and deleted_date > end_date:
                return False
        return True

    query = db.collection("Deleted_Uploads")
    items, next_cursor = paginate(query, cursor, page_size, keep, order_field="deleted_at")

    # deleted_by is always an admin/supervisor/super_admin account (only
    # those types can ever trigger a delete - see
    # _user_type_allowed_for_record_actions and require_admin), so the same
    # username -> display_name lookup the Audit Trail uses applies here too.
    display_names = _admin_display_names()
    for item in items:
        item["deleted_by_display_name"] = display_names.get(item.get("deleted_by"))

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
        "page_size": page_size,
    }
