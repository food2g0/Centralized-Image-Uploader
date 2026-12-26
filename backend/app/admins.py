"""
Super Admin account management: full CRUD over the Admin collection -
create new admin accounts (username, password, group, brand), edit any of
those fields on existing ones, delete accounts. Every action is audit-logged.
"""
from fastapi import APIRouter, Depends, HTTPException

from app.firebase import db
from app.auth import require_super_admin
from app.audit import log_event
from app.models import AdminAccount, AdminCreateRequest, AdminUpdateRequest
from app.password_utils import hash_password

router = APIRouter(prefix="/admins", tags=["admins"])

VALID_BRANDS = {"Brand A", "Brand B", "Both"}
# Only "supervisor" is handled for now (matches what was explicitly asked
# for: unscoped access to every group and both brands, same meaning the
# Tkinter app already gives that role - see group_keys.py's
# admin_scope_group/admin_brand_allowed). Not opening this up to arbitrary
# strings, since other role values (e.g. "liaison-compliance") already mean
# something specific elsewhere in the Tkinter app that this form doesn't
# model or intend to grant.
VALID_ROLES = {"", "supervisor"}


def _validate_brand(brand: str) -> None:
    if brand not in VALID_BRANDS:
        raise HTTPException(status_code=400, detail="brand must be 'Brand A', 'Brand B', or 'Both'")


def _validate_role(role: str) -> None:
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="role must be empty or 'supervisor'")


@router.get("", response_model=list[AdminAccount])
def list_admins(current_user: dict = Depends(require_super_admin)):
    docs = db.collection("Admin").stream()
    out = []
    for doc in docs:
        data = doc.to_dict() or {}
        out.append(AdminAccount(
            doc_id=doc.id,
            username=data.get("username", ""),
            group=data.get("group"),
            brand=data.get("brand", "Brand A"),
            display_name=data.get("display_name"),
            role=data.get("role"),
        ))
    return out


@router.post("", response_model=AdminAccount)
def create_admin(payload: AdminCreateRequest, current_user: dict = Depends(require_super_admin)):
    username = payload.username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Username cannot be empty")

    # Required, not optional - the whole point is that an audit entry
    # traces back to an actual person, not a generic account label.
    display_name = payload.display_name.strip()
    if not display_name:
        raise HTTPException(status_code=400, detail="Display name is required")

    _validate_brand(payload.brand)
    role = (payload.role or "").strip().lower()
    _validate_role(role)

    existing = list(db.collection("Admin").where("username", "==", username).stream())
    if existing:
        raise HTTPException(status_code=409, detail=f"Username '{username}' already exists")

    doc_data = {
        "username": username,
        "password": hash_password(payload.password),
        "group": payload.group,
        "brand": payload.brand,
        "display_name": display_name,
        "role": role or None,
    }

    _, doc_ref = db.collection("Admin").add(doc_data)

    log_event(
        actor=current_user.get("sub", "unknown"),
        action="admin_account_created",
        details={
            "username": username, "display_name": display_name,
            "group": payload.group, "brand": payload.brand, "role": role or None,
        },
        brand=payload.brand,
    )

    return AdminAccount(
        doc_id=doc_ref.id,
        username=username,
        group=payload.group,
        brand=payload.brand,
        display_name=display_name,
        role=role or None,
    )


@router.patch("/{doc_id}", response_model=AdminAccount)
def update_admin(doc_id: str, payload: AdminUpdateRequest, current_user: dict = Depends(require_super_admin)):
    ref = db.collection("Admin").document(doc_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Admin account not found")

    updates = {}
    if payload.username is not None:
        new_username = payload.username.strip()
        if not new_username:
            raise HTTPException(status_code=400, detail="Username cannot be empty")
        if new_username != snap.to_dict().get("username"):
            clash = list(db.collection("Admin").where("username", "==", new_username).stream())
            if clash:
                raise HTTPException(status_code=409, detail=f"Username '{new_username}' already exists")
        updates["username"] = new_username
    if payload.password is not None and payload.password != "":
        # Plaintext, matching the existing record - not hashed like a brand
        # new account's password (see create_admin above), because this is
        # an EXISTING account that may still log into the frozen Tkinter
        # app, which can only ever do a plaintext comparison. Hashing a
        # reset password here would lock that person out of Tkinter.
        updates["password"] = payload.password
    if payload.group is not None:
        updates["group"] = payload.group
    if payload.brand is not None:
        _validate_brand(payload.brand)
        updates["brand"] = payload.brand
    if payload.display_name is not None:
        new_display_name = payload.display_name.strip()
        if not new_display_name:
            raise HTTPException(status_code=400, detail="Display name cannot be empty")
        updates["display_name"] = new_display_name
    if payload.role is not None:
        role = payload.role.strip().lower()
        _validate_role(role)
        updates["role"] = role or None

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")

    ref.update(updates)

    log_event(
        actor=current_user.get("sub", "unknown"),
        action="admin_account_updated",
        details={
            "doc_id": doc_id,
            "username": updates.get("username", snap.to_dict().get("username")),
            "changes": {k: v for k, v in updates.items() if k != "password"},
        },
        brand=updates.get("brand", snap.to_dict().get("brand")),
    )

    merged = {**snap.to_dict(), **updates}
    return AdminAccount(
        doc_id=doc_id,
        username=merged.get("username", ""),
        group=merged.get("group"),
        brand=merged.get("brand", "Brand A"),
        display_name=merged.get("display_name"),
        role=merged.get("role"),
    )


@router.delete("/{doc_id}")
def delete_admin(doc_id: str, current_user: dict = Depends(require_super_admin)):
    ref = db.collection("Admin").document(doc_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Admin account not found")

    username = snap.to_dict().get("username", "")
    ref.delete()

    log_event(
        actor=current_user.get("sub", "unknown"),
        action="admin_account_deleted",
        details={"doc_id": doc_id, "username": username},
        brand=snap.to_dict().get("brand"),
    )

    return {"success": True, "message": f"Deleted admin '{username}'"}
