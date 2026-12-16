from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import get_current_user
from app.audit import get_audit_log
from app.group_keys import admin_brand_allowed

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
def list_audit_log(
    brand: Optional[str] = Query(None, description="Filter to one brand, e.g. 'Brand A' or 'Brand B'"),
    action: Optional[str] = Query(None, description="Filter to one action type, e.g. 'login'"),
    actor: Optional[str] = Query(None, description="Case-insensitive substring match on actor username"),
    cursor: Optional[str] = Query(None, description="Opaque cursor from a previous response's next_cursor"),
    page_size: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    """Brand is a toggle, not a per-account lock for a "Both"-brand admin:
    that account can work both Brand A and Brand B. A single-brand admin is
    actually confined to their own brand - admin_brand_allowed() enforces
    it, not just the default below. If they don't pass one, default to
    their account's own brand field; super_admin or a "Both" admin with no
    brand param sees all."""
    if not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")
    if brand is None and current_user.get("user_type") not in ("super_admin",):
        account_brand = current_user.get("brand", "Brand A")
        if account_brand and account_brand.strip().lower() != "both":
            brand = account_brand
    return get_audit_log(
        current_user, brand=brand, action=action, actor=actor, cursor=cursor, page_size=page_size
    )
