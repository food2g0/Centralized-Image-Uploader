"""
Transaction Types API - mirrors the Super Admin "Manage Transaction Types"
feature from the desktop app, over HTTP. Visibility is driven by the same
hidden_groups mechanism (now including brandb_* keys for Brand B).
"""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from firebase_admin.firestore import FieldFilter

from app.firebase import db
from app.auth import get_current_user, require_super_admin
from app.audit import log_event
from app.cache import TTLCache
from app.group_keys import admin_brand_allowed, resolve_group_key_for_request

router = APIRouter(prefix="/transaction-types", tags=["transaction-types"])

# Transaction_Types is small and barely changes (a super admin occasionally
# adds/renames/hides one), but _visible_names() below is called on nearly
# every upload form load/filter AND on every single confirm_upload
# (uploads.py validates the chosen type against it per upload) - the
# hottest read path in the app by request volume. Same BigQuery-confirmed
# cost reasoning as branches.py's _branches_cache. invalidate() is called
# from every endpoint below that writes to this collection.
_types_cache: TTLCache[list[dict]] = TTLCache(ttl_seconds=120)


def _get_all_types() -> list[dict]:
    def fetch() -> list[dict]:
        docs = db.collection("Transaction_Types").stream()
        out = []
        for doc in docs:
            data = doc.to_dict() or {}
            data["id"] = doc.id
            out.append(data)
        out.sort(key=lambda t: (t.get("order", 9999), t.get("name", "")))
        return out

    return _types_cache.get_or_set(fetch)


def _visible_types(group_key: Optional[str]) -> list[dict]:
    out = []
    for t in _get_all_types():
        if not t.get("active", True) or not t.get("name"):
            continue
        if group_key and group_key in (t.get("hidden_groups") or []):
            continue
        out.append({"name": t["name"], "lotes_required": t.get("lotes_required", True)})
    return out


def _visible_names(group_key: Optional[str]) -> list[str]:
    return [t["name"] for t in _visible_types(group_key)]


@router.get("/visible")
def list_visible_types(
    group: Optional[str] = Query(None),
    brand: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """What this user's upload dropdown / filter options should show.
    Branches pass `brand` explicitly (their own Brand A/Brand B toggle);
    admins get it from their account unless they override it - and a
    single-brand admin can't override it to the OTHER brand at all."""
    if not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")
    key = resolve_group_key_for_request(current_user, explicit_group=group, explicit_brand=brand)
    detailed = _visible_types(key)
    return {"group_key": key, "types": [t["name"] for t in detailed], "types_detailed": detailed}


@router.get("")
def list_all_types(current_user: dict = Depends(require_super_admin)):
    return _get_all_types()


@router.post("")
def create_type(payload: dict, current_user: dict = Depends(require_super_admin)):
    name = (payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name cannot be empty")

    existing = list(db.collection("Transaction_Types").where(filter=FieldFilter("name", "==", name)).stream())
    if existing:
        raise HTTPException(status_code=409, detail=f"'{name}' already exists")

    count = len(list(db.collection("Transaction_Types").stream()))
    doc_data = {
        "name": name,
        "lotes_required": bool(payload.get("lotes_required", True)),
        "order": count + 1,
        "active": True,
        "hidden_groups": [],
        "created_at": datetime.datetime.now(datetime.timezone.utc),
        "created_by": current_user.get("sub", "unknown"),
    }
    _, doc_ref = db.collection("Transaction_Types").add(doc_data)

    _types_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="transaction_type_created",
              details={"name": name})
    return {"id": doc_ref.id, **doc_data}


@router.patch("/{type_id}")
def update_type(type_id: str, payload: dict, current_user: dict = Depends(require_super_admin)):
    ref = db.collection("Transaction_Types").document(type_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Transaction type not found")

    updates = {}
    if "name" in payload and payload["name"] is not None:
        name = payload["name"].strip()
        if not name:
            raise HTTPException(status_code=400, detail="Name cannot be empty")
        updates["name"] = name
    if "lotes_required" in payload and payload["lotes_required"] is not None:
        updates["lotes_required"] = bool(payload["lotes_required"])
    if "active" in payload and payload["active"] is not None:
        updates["active"] = bool(payload["active"])
    if "hidden_groups" in payload and payload["hidden_groups"] is not None:
        updates["hidden_groups"] = list(payload["hidden_groups"])
    if "order" in payload and payload["order"] is not None:
        updates["order"] = int(payload["order"])

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")

    ref.update(updates)
    _types_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="transaction_type_updated",
              details={"id": type_id, "name": updates.get("name", snap.to_dict().get("name")), "changes": updates})
    return {"id": type_id, **{**snap.to_dict(), **updates}}


@router.post("/{type_id}/deactivate")
def deactivate_type(type_id: str, current_user: dict = Depends(require_super_admin)):
    ref = db.collection("Transaction_Types").document(type_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Transaction type not found")
    ref.update({"active": False})
    _types_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="transaction_type_deactivated",
              details={"id": type_id, "name": snap.to_dict().get("name")})
    return {"success": True}


@router.post("/unhide-all")
def unhide_all_types(current_user: dict = Depends(require_super_admin)):
    docs = list(db.collection("Transaction_Types").stream())
    count = 0
    for doc in docs:
        data = doc.to_dict() or {}
        if data.get("hidden_groups"):
            doc.reference.update({"hidden_groups": []})
            count += 1
    _types_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="transaction_types_unhide_all",
              details={"count": count})
    return {"success": True, "message": f"Unhid {count} transaction type(s)"}
