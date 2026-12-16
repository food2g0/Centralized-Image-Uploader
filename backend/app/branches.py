"""
Branches API - mirrors the Super Admin "Manage Branches" feature and the
branch-listing logic admin dashboards use, over HTTP. Same hidden_groups
mechanism as transaction types (legacy global 'hidden' flag OR per-group key,
now including brandb_* for Brand B).
"""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from firebase_admin.firestore import FieldFilter

from app.firebase import db
from app.auth import get_current_user, require_super_admin
from app.audit import log_event
from app.cache import TTLCache
from app.group_keys import (
    admin_brand_allowed,
    admin_scope_group,
    branch_in_scope,
    corps_for_group,
    is_liaison_compliance,
    normalize_group_key,
    resolve_group_key_for_request,
)

router = APIRouter(prefix="/branches", tags=["branches"])

# Branches operate on Philippine business days - "today"/"yesterday" must be
# computed in local time, not raw UTC, or they'd be wrong for ~8 hours
# around every midnight (e.g. 2am Manila is still "yesterday" in UTC). Fixed
# offset (not zoneinfo/"Asia/Manila") since the Philippines has no DST and
# this avoids depending on a tzdata package being present in the runtime.
MANILA_TZ = datetime.timezone(datetime.timedelta(hours=8))


def _branch_hidden_for_group(data: dict, group: Optional[str]) -> bool:
    if data.get("hidden", False):
        return True
    if group and group in (data.get("hidden_groups") or []):
        return True
    # BSP mode (Brand B) can additionally hide every branch an admin has
    # tagged "not registered" (see set_branch_registered), but only while a
    # Super Admin has the bsp-settings toggle on - Brand A always shows
    # every branch regardless of this flag.
    if group and group.startswith("brandb_") and not data.get("registered", True) and _hide_unregistered_enabled():
        return True
    return False


# Branches_Index is small (a few hundred docs) and barely changes - an
# admin adds/renames/closes a branch occasionally, not every request - but
# used to be read in full (or corp-prefiltered) on nearly every page load
# across the whole app (branch dropdowns, Branch Activity, Branch
# Accounts). BigQuery billing export confirmed Firestore read ops as the
# single largest cost line item once real traffic hit the web app, so this
# now serves every caller from one shared, short-lived cache of the WHOLE
# collection instead of a fresh Firestore read per call. invalidate() is
# called from every endpoint below that writes to this collection, so an
# admin's own change is never hidden behind the cache for its own view.
_branches_cache: TTLCache[list[dict]] = TTLCache(ttl_seconds=120)

# Single site-wide switch (Super Admin only), same App_Settings/TTLCache
# pattern as site_theme.py - whether BSP mode (Brand B) should actually hide
# branches tagged "not registered", separately from the per-branch tag
# itself so an admin can tag branches ahead of time without immediately
# hiding anything until Super Admin flips this on.
_bsp_settings_cache: TTLCache[bool] = TTLCache(ttl_seconds=60)


def _bsp_settings_doc():
    return db.collection("App_Settings").document("bsp_mode")


def _hide_unregistered_enabled() -> bool:
    def fetch() -> bool:
        snap = _bsp_settings_doc().get()
        data = snap.to_dict() if snap.exists else {}
        return bool((data or {}).get("hide_unregistered_branches", False))

    return _bsp_settings_cache.get_or_set(fetch)


def _fetch_all_branches_uncached() -> list[dict]:
    out = []
    for doc in db.collection("Branches_Index").stream():
        data = doc.to_dict() or {}
        out.append({
            "branch": doc.id,
            "corporations": data.get("corporations", []),
            "hidden": data.get("hidden", False),
            "hidden_groups": data.get("hidden_groups", []),
            "closed": data.get("closed", False),
            "registered": data.get("registered", True),
            "last_updated": data.get("last_updated"),
        })
    out.sort(key=lambda b: b["branch"])
    return out


def _get_all_branches(corp_prefilter: Optional[list[str]] = None) -> list[dict]:
    """corp_prefilter now only narrows the cached result in Python, not the
    Firestore query itself - trades a larger individual cache-miss read for
    eliminating near-duplicate reads across every group/brand combination
    that hits this within the same TTL window. branch_in_scope() downstream
    is still the real authorization check, same as before."""
    all_branches = _branches_cache.get_or_set(_fetch_all_branches_uncached)
    if not corp_prefilter:
        return all_branches
    prefilter_set = set(corp_prefilter)
    return [b for b in all_branches if prefilter_set & set(b["corporations"])]


def _require_branch_management(current_user: dict) -> None:
    if current_user.get("user_type") not in ("admin", "supervisor", "super_admin"):
        raise HTTPException(status_code=403, detail="Not authorized")


@router.get("/visible")
def list_visible_branches(
    group: Optional[str] = Query(None),
    brand: Optional[str] = Query(None),
    corporations: Optional[str] = Query(None, description="Comma-separated corporation names to filter by"),
    current_user: dict = Depends(get_current_user),
):
    """Branches visible for this user's group/brand, optionally narrowed to
    a specific corporation set (what an admin dashboard's own group covers).
    Same group-ownership scoping as Branch Activity/Branch Accounts - an
    admin shouldn't see another group's branch here just because it was
    never explicitly hidden.

    Head Office accounts normally have no business calling this at all -
    they're not tied to a group. The one exception is Liaison-Compliance,
    which gets a read-only "Branch KYC" view and picks WHICH group to
    inspect (not confined to one), mirroring the Tkinter app's 3-button
    group picker for that one role - handled as an isolated path so it
    can't affect the admin/supervisor scoping above."""
    if current_user.get("user_type") == "head_office":
        if not is_liaison_compliance(current_user):
            raise HTTPException(status_code=403, detail="Head Office accounts cannot browse branch uploads")
        if not group:
            raise HTTPException(status_code=400, detail="group is required")
        # Liaison-Compliance bypasses the hidden_groups check entirely - it's a compliance review tool.
        scope_group = normalize_group_key(group)
        corp_filter = {c.strip().upper() for c in corporations.split(",")} if corporations else None
        branches = []
        for b in _get_all_branches(corps_for_group(scope_group)):
            if not branch_in_scope(b["branch"], b["corporations"], scope_group):
                continue
            if corp_filter and not ({c.upper() for c in b["corporations"]} & corp_filter):
                continue
            branches.append(b["branch"])
        return {"group_key": scope_group, "branches": sorted(branches)}

    if not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    key = resolve_group_key_for_request(current_user, explicit_group=group, explicit_brand=brand)
    scope_group = admin_scope_group(current_user)
    corp_filter = {c.strip().upper() for c in corporations.split(",")} if corporations else None

    branches = []
    for b in _get_all_branches(corps_for_group(scope_group)):
        if _branch_hidden_for_group(b, key):
            continue
        if not branch_in_scope(b["branch"], b["corporations"], scope_group):
            continue
        if corp_filter and not ({c.upper() for c in b["corporations"]} & corp_filter):
            continue
        branches.append(b["branch"])
    return {"group_key": key, "branches": sorted(branches)}


@router.get("")
def list_all_branches(current_user: dict = Depends(require_super_admin)):
    return _get_all_branches()


@router.get("/closed")
def list_closed_branches(
    brand: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """Branches currently tagged closed, scoped to this admin's group - the
    counterpart to PATCH .../closed, so a closed branch can be found again
    to reopen it (branch_activity excludes them entirely, same reason
    Branches_Index's hidden/hidden_groups list needs set_branch_visibility
    as its own lookup rather than relying on the already-filtered views)."""
    _require_branch_management(current_user)
    if not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    scope_group = admin_scope_group(current_user)
    branches = []
    for b in _get_all_branches(corps_for_group(scope_group)):
        if not b["closed"]:
            continue
        if not branch_in_scope(b["branch"], b["corporations"], scope_group):
            continue
        branches.append(b["branch"])
    return {"branches": sorted(branches)}


@router.get("/unregistered")
def list_unregistered_branches(
    brand: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """Branches currently tagged not-registered, scoped to this admin's
    group - the counterpart to PATCH .../registered, same shape as
    list_closed_branches above. Independent of whether BSP mode is actually
    hiding them right now (see bsp-settings) - an admin tags branches ahead
    of time, Super Admin separately decides whether that tag takes effect."""
    _require_branch_management(current_user)
    if not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    scope_group = admin_scope_group(current_user)
    branches = []
    for b in _get_all_branches(corps_for_group(scope_group)):
        if b["registered"]:
            continue
        if not branch_in_scope(b["branch"], b["corporations"], scope_group):
            continue
        branches.append(b["branch"])
    return {"branches": sorted(branches)}


@router.get("/bsp-settings")
def get_bsp_settings(current_user: dict = Depends(get_current_user)):
    return {"hide_unregistered_branches": _hide_unregistered_enabled()}


@router.post("/bsp-settings")
def set_bsp_settings(payload: dict, current_user: dict = Depends(require_super_admin)):
    hide = bool(payload.get("hide_unregistered_branches"))
    _bsp_settings_doc().set({"hide_unregistered_branches": hide}, merge=True)
    _bsp_settings_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="bsp_settings_updated",
              details={"hide_unregistered_branches": hide})
    return {"success": True, "hide_unregistered_branches": hide}


@router.get("/activity")
def branch_activity(
    group: Optional[str] = Query(None),
    brand: Optional[str] = Query(None),
    date: Optional[str] = Query(None, description="YYYY-MM-DD, Manila-local; defaults to today"),
    current_user: dict = Depends(get_current_user),
):
    """Which visible branches had NO upload on the given calendar day
    (Manila-local; defaults to today). Branches_Index.last_updated still
    supplies the "last upload" / "days inactive" context columns cheaply
    (one doc per branch), but answering "did branch X upload on THIS
    specific day" needs an actual Uploaded_Images query scoped to that
    day's UTC range - a single day's worth of records company-wide, not
    the full history, so still a bounded, cheap read."""
    if not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    key = resolve_group_key_for_request(current_user, explicit_group=group, explicit_brand=brand)
    scope_group = admin_scope_group(current_user)
    now = datetime.datetime.now(datetime.timezone.utc)

    if date:
        try:
            target_date = datetime.date.fromisoformat(date)
        except ValueError:
            raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")
    else:
        target_date = now.astimezone(MANILA_TZ).date()

    day_start = datetime.datetime.combine(target_date, datetime.time.min, tzinfo=MANILA_TZ)
    day_end = day_start + datetime.timedelta(days=1)

    corp_prefilter = corps_for_group(scope_group)

    # Scoped to this admin's own group's corporations when there is one -
    # this used to read every upload company-wide for the day regardless
    # of caller, the single biggest Firestore read-ops line item once real
    # traffic hit the web app (confirmed via BigQuery billing export).
    # super_admin/global_reliance still read the full day (corp_prefilter
    # is None for both - nothing to narrow by).
    uploaded_branches = set()
    day_query = (
        db.collection("Uploaded_Images")
        .where(filter=FieldFilter("timestamp", ">=", day_start))
        .where(filter=FieldFilter("timestamp", "<", day_end))
    )
    if corp_prefilter:
        day_query = day_query.where(filter=FieldFilter("corporations", "in", corp_prefilter))
    for doc in day_query.stream():
        branch_name = (doc.to_dict() or {}).get("branch")
        if branch_name:
            uploaded_branches.add(branch_name)

    items = []
    for data in _get_all_branches(corp_prefilter):
        # A closed branch is expected to have no activity - it shouldn't
        # clutter the monitor or skew the Total/Active/No-Upload counts.
        # This is purely a reporting tag: it doesn't touch the branch
        # account's ability to log in, and Uploads/branch selectors are
        # untouched too, so admins can still browse its historical uploads.
        if data.get("closed", False):
            continue
        if _branch_hidden_for_group(data, key):
            continue
        branch_name = data["branch"]
        if not branch_in_scope(branch_name, data.get("corporations", []), scope_group):
            continue
        last_updated = data.get("last_updated")
        days_inactive = (now - last_updated).days if last_updated else None
        uploaded_on_date = branch_name in uploaded_branches
        items.append({
            "branch": branch_name,
            "corporations": data.get("corporations", []),
            "last_upload": last_updated.isoformat() if last_updated else None,
            "days_inactive": days_inactive,
            "uploaded_on_date": uploaded_on_date,
            "inactive": not uploaded_on_date,
        })

    items.sort(key=lambda b: (not b["inactive"], -(b["days_inactive"] if b["days_inactive"] is not None else 10**9), b["branch"]))
    return {
        "group_key": key,
        "date": target_date.isoformat(),
        "total_branches": len(items),
        "inactive_count": sum(1 for i in items if i["inactive"]),
        "branches": items,
    }


@router.patch("/{branch_name}/closed")
def set_branch_closed(branch_name: str, payload: dict, current_user: dict = Depends(get_current_user)):
    """Tags a branch as closed/reopened - a reporting flag only (see
    branch_activity's exclusion above). Deliberately separate from
    hidden/hidden_groups (which hides a branch from Uploads/dropdowns
    entirely) and from the branch account's own disabled flag (Users_db) -
    neither is touched here, so a closed branch's past uploads stay
    browsable and its account keeps working."""
    _require_branch_management(current_user)
    closed = bool(payload.get("closed"))

    ref = db.collection("Branches_Index").document(branch_name)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Branch not found")
    data = snap.to_dict() or {}

    if current_user.get("user_type") != "super_admin":
        scope_group = admin_scope_group(current_user)
        if not branch_in_scope(branch_name, data.get("corporations", []), scope_group):
            raise HTTPException(status_code=403, detail="This branch is outside your group")

    ref.set({"closed": closed}, merge=True)
    _branches_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="branch_closed_updated",
              details={"branch": branch_name, "closed": closed})
    return {"success": True, "branch": branch_name, "closed": closed}


@router.patch("/{branch_name}/registered")
def set_branch_registered(branch_name: str, payload: dict, current_user: dict = Depends(get_current_user)):
    """Tags a branch as BSP-registered or not, from Branch Accounts. On its
    own this does nothing visible - it only hides the branch once Super
    Admin also turns on bsp-settings' hide_unregistered_branches, and even
    then only within Brand B (BSP mode) group contexts (see
    _branch_hidden_for_group). Independent of closed/hidden/hidden_groups
    and of the branch account's own disabled flag, same reasoning as
    set_branch_closed above."""
    _require_branch_management(current_user)
    registered = bool(payload.get("registered", True))

    ref = db.collection("Branches_Index").document(branch_name)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Branch not found")
    data = snap.to_dict() or {}

    if current_user.get("user_type") != "super_admin":
        scope_group = admin_scope_group(current_user)
        if not branch_in_scope(branch_name, data.get("corporations", []), scope_group):
            raise HTTPException(status_code=403, detail="This branch is outside your group")

    ref.set({"registered": registered}, merge=True)
    _branches_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="branch_registered_updated",
              details={"branch": branch_name, "registered": registered})
    return {"success": True, "branch": branch_name, "registered": registered}


@router.patch("/{branch_name}/visibility")
def set_branch_visibility(branch_name: str, payload: dict, current_user: dict = Depends(require_super_admin)):
    hidden_groups = payload.get("hidden_groups")
    if hidden_groups is None:
        raise HTTPException(status_code=400, detail="hidden_groups is required (can be an empty list)")

    db.collection("Branches_Index").document(branch_name).set(
        {"hidden_groups": list(hidden_groups), "hidden": False}, merge=True
    )
    _branches_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="branch_visibility_updated",
              details={"branch": branch_name, "hidden_groups": hidden_groups})
    return {"success": True, "branch": branch_name, "hidden_groups": hidden_groups}


@router.post("/unhide-all")
def unhide_all_branches_endpoint(current_user: dict = Depends(require_super_admin)):
    docs = list(db.collection("Branches_Index").stream())
    count = 0
    for doc in docs:
        data = doc.to_dict() or {}
        if data.get("hidden") or data.get("hidden_groups"):
            doc.reference.set({"hidden": False, "hidden_groups": []}, merge=True)
            count += 1
    _branches_cache.invalidate()
    log_event(actor=current_user.get("sub", "unknown"), action="branches_unhide_all", details={"count": count})
    return {"success": True, "message": f"Unhid {count} branch(es)"}
