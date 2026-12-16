"""
Audit trail: one shared helper, called from every endpoint that changes or
accesses something worth being accountable for (per the "log everything"
scope: uploads, deletes, edits, logins, settings changes). Entries land in
the Audit_Log collection and are queryable per brand from the admin side.
"""
import datetime
from typing import Optional

from app.firebase import db
from app.cache import TTLCache
from app.group_keys import admin_scope_group, branch_in_scope
from app.pagination import paginate

_admin_display_names_cache: TTLCache[dict[str, str]] = TTLCache(ttl_seconds=120)


def log_event(actor: str, action: str, details: Optional[dict] = None, brand: Optional[str] = None):
    try:
        db.collection("Audit_Log").add({
            "actor": actor,
            "action": action,
            "details": details or {},
            "brand": brand,
            "timestamp": datetime.datetime.now(datetime.timezone.utc),
        })
    except Exception as e:
        # Audit logging must never break the action it's logging
        print(f"[audit] Failed to log event: {e}")


def _count(query) -> int:
    result = query.count().get()
    return int(result[0][0].value)


def _admin_display_names() -> dict[str, str]:
    """username -> display_name, for admin/supervisor accounts only -
    that's the one account type this matters for (the Admin1/Admin2/Admin3
    style usernames the audit trail used to be stuck showing). Branch and
    Head Office accounts don't have a display_name concept yet. One cheap
    query regardless of how many audit entries reference these accounts -
    the Admin collection is small - cached briefly since every Audit Trail
    page view/filter change used to re-read it in full."""
    def fetch() -> dict[str, str]:
        names: dict[str, str] = {}
        for doc in db.collection("Admin").stream():
            data = doc.to_dict() or {}
            username = data.get("username")
            display_name = data.get("display_name")
            if username and display_name:
                names[username] = display_name
        return names

    return _admin_display_names_cache.get_or_set(fetch)


def get_audit_log(
    current_user: dict,
    brand: Optional[str] = None,
    action: Optional[str] = None,
    actor: Optional[str] = None,
    cursor: Optional[str] = None,
    page_size: int = 50,
) -> dict:
    """Cursor-paginated. Login/logout events are an exception to the brand
    filter: branch accounts don't have one fixed brand (brand is a
    per-upload lens for them, not an account property), so a branch's
    login/logout is stored with brand=None and would be invisible under
    any single-brand filter if brand were matched strictly - they're kept
    visible under every brand's view instead.

    Because of that exception brand can't always be pushed to Firestore,
    so (like action/actor) it's applied as a Python-side filter inside
    paginate() rather than a query .where() - paginate() still has no
    cutoff, just scans in batches. total_count is only computed (a cheap
    count() aggregation, not a full read) when there's no Python-side
    filter active and the viewer is unscoped (super_admin) - once
    brand/action/actor narrow things, or a group-scoped admin is viewing,
    an exact total isn't knowable without scanning everything.

    A branch account's own login/logout entries are further scoped to the
    viewing admin's group (via the branch/corporations captured in the
    entry's details at login time) - a group-1 admin shouldn't see a
    group-3 branch's login activity. Entries from before this existed
    (missing that detail) are excluded for a scoped viewer rather than
    assumed in-scope; super_admin is unscoped and sees everything."""
    query = db.collection("Audit_Log")
    scope_group = admin_scope_group(current_user)

    def keep(data: dict) -> bool:
        is_login_logout = data.get("action") in ("login", "logout")
        if brand and not is_login_logout and data.get("brand") != brand:
            return False
        if action and data.get("action") != action:
            return False
        if actor and actor.lower() not in (data.get("actor") or "").lower():
            return False
        if is_login_logout and scope_group is not None:
            entry_details = data.get("details") or {}
            if entry_details.get("user_type") == "branch":
                entry_branch = entry_details.get("branch")
                entry_corp = entry_details.get("corporations")
                if not entry_branch or not branch_in_scope(entry_branch, entry_corp, scope_group):
                    return False
        return True

    items, next_cursor = paginate(query, cursor, page_size, keep)

    exact_count_possible = not action and not actor and not brand and scope_group is None
    total_count = _count(query) if exact_count_possible else None

    display_names = _admin_display_names()
    for item in items:
        item["actor_display_name"] = display_names.get(item.get("actor"))

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
        "total_count": total_count,
        "page_size": page_size,
    }
