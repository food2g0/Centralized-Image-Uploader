"""
Site Theme API - a single site-wide seasonal theme toggle a Super Admin
controls ("none"/"christmas"/"newyear"), applied to every user. GET
is public (no auth) so the Login screen can pick it up before anyone signs
in; POST is Super Admin only. Cached briefly like branches.py/
transaction_types.py's small-collection reads, since this is checked on
every single page load across the whole app.
"""
from fastapi import APIRouter, Depends, HTTPException

from app.firebase import db
from app.auth import require_super_admin
from app.audit import log_event
from app.cache import TTLCache

router = APIRouter(prefix="/theme", tags=["theme"])

VALID_THEMES = {"none", "christmas", "newyear"}
_theme_cache: TTLCache[str] = TTLCache(ttl_seconds=60)


def _theme_doc():
    return db.collection("App_Settings").document("site_theme")


@router.get("")
def get_site_theme():
    def fetch() -> str:
        snap = _theme_doc().get()
        data = snap.to_dict() if snap.exists else {}
        theme = (data or {}).get("theme", "none")
        return theme if theme in VALID_THEMES else "none"

    return {"theme": _theme_cache.get_or_set(fetch)}


@router.post("")
def set_site_theme(payload: dict, current_user: dict = Depends(require_super_admin)):
    theme = (payload.get("theme") or "none").strip().lower()
    if theme not in VALID_THEMES:
        raise HTTPException(status_code=400, detail=f"theme must be one of {sorted(VALID_THEMES)}")
    _theme_doc().set({"theme": theme}, merge=True)
    _theme_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="site_theme_updated", details={"theme": theme})
    return {"success": True, "theme": theme}
