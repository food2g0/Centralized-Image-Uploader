"""
Group key resolution, shared by transaction-types/branches/uploads.

Brand is a per-REQUEST lens, not a fixed account property for branches: the
same branch account uploads under Brand A (full type list) or Brand B
(BSP-mode-limited type list) depending on which the user picked for that
specific upload/query, passed as an explicit `brand` param. Admin accounts
still get their brand from their own account record, unless they override it
with an explicit param.
"""
from typing import Optional, Union

from app.corporations_data import (
    group1_corporations,
    group2_corporations,
    group3_corporations,
    global_reliance_branches,
)

_GLOBAL_RELIANCE_BRANCHES_UPPER = {b.strip().upper() for b in global_reliance_branches}

_CORPS_BY_GROUP = {
    "group1": group1_corporations,
    "group2": group2_corporations,
    "group3": group3_corporations,
}

GROUP_LABELS = {
    "group1": "Group 1", "group2": "Group 2", "group3": "Group 3", "global_reliance": "Global Reliance",
    "brandb_group1": "Brand B - Group 1", "brandb_group2": "Brand B - Group 2",
    "brandb_group3": "Brand B - Group 3", "brandb_global_reliance": "Brand B - Global Reliance",
}


def normalize_group_key(group: str) -> str:
    g = (group or "").strip().lower().replace(" ", "")
    if "globalreliance" in g:
        return "global_reliance"
    if "group1" in g:
        return "group1"
    if "group2" in g:
        return "group2"
    if "group3" in g:
        return "group3"
    return g


def resolve_branch_group_key(corporation: str) -> str:
    """Which base group (never brandb_-prefixed) a branch's corporation belongs to."""
    corp_upper = (corporation or "").strip().upper()
    if corp_upper in {c.upper() for c in group1_corporations}:
        return "group1"
    if corp_upper in {c.upper() for c in group2_corporations}:
        return "group2"
    if corp_upper in {c.upper() for c in group3_corporations}:
        return "group3"
    return "group1"


def resolve_group_key_for_request(
    current_user: dict, explicit_group: Optional[str] = None, explicit_brand: Optional[str] = None
) -> str:
    """The effective hidden_groups key for this user's request."""
    user_type = current_user.get("user_type")

    if user_type == "branch":
        base_key = resolve_branch_group_key(current_user.get("corporations", ""))
        brand = (explicit_brand or "Brand A").strip().lower()
        if brand == "brand b":
            return f"brandb_{base_key}"
        return base_key

    group = explicit_group or current_user.get("group", "")
    base_key = normalize_group_key(group)
    brand = (explicit_brand or current_user.get("brand") or "Brand A").strip().lower()
    if brand == "brand b":
        return f"brandb_{base_key}"
    return base_key


def admin_scope_group(current_user: dict) -> Optional[str]:
    """Which group an admin's branch-management queries (Branch Activity,
    Branch Accounts) should be scoped to. None means unscoped - super_admin
    gets that, and so does "supervisor": matches the Tkinter app's own
    meaning of that role (login_gui.py's show_group_selection_for_supervisor
    lets a supervisor pick ANY group, rather than being locked to one like a
    regular admin). Every other admin is confined to their own account's
    group."""
    if current_user.get("user_type") in ("super_admin", "supervisor"):
        return None
    return normalize_group_key(current_user.get("group", ""))


def admin_brand_allowed(current_user: dict, brand: Optional[str]) -> bool:
    """Whether an admin/supervisor account may access the given brand's
    data - a REAL restriction (every brand-scoped endpoint takes `brand` as
    a caller-supplied param, so this has to be enforced server-side, not
    just assumed from what the UI offers). super_admin, "supervisor" (same
    unscoped reasoning as admin_scope_group above - a supervisor isn't
    confined to one brand any more than they're confined to one group), and
    accounts tagged "Both" can access either brand; any other admin is
    confined to exactly their own account's brand. Branch and Head Office
    accounts aren't scoped by this at all - they pick their own brand
    per-request (not an account property) and are authorized elsewhere."""
    user_type = current_user.get("user_type")
    if user_type not in ("admin", "supervisor"):
        return True
    if user_type == "supervisor":
        return True
    account_brand = (current_user.get("brand") or "Brand A").strip()
    if account_brand.lower() == "both":
        return True
    if brand is None:
        return True
    return brand.strip().lower() == account_brand.lower()


def is_liaison_compliance(current_user: dict) -> bool:
    """Head Office accounts in the Liaison-Compliance department get a
    bonus read-only view into branch uploads (KYC documents), for any of
    the three groups rather than being tied to one - matches the Tkinter
    app's exact detection (role or department containing "liaison",
    case-insensitive) and its 3-button group picker for this one role."""
    role = (current_user.get("role") or "").lower()
    department = (current_user.get("department") or "").lower()
    return "liaison" in role or "liaison" in department


def corps_for_group(scope_group: Optional[str]) -> Optional[list[str]]:
    """Corporation names belonging to scope_group, for pushing a cheap
    Firestore array_contains_any/in pre-filter BEFORE streaming a
    collection - cuts how many docs get read for a group-scoped admin,
    instead of reading every branch/account and discarding most of them in
    Python. This is purely a read-volume optimization: branch_in_scope()
    is still the real, authoritative check and must still run on whatever
    this pre-filter returns. None for super_admin (unscoped - nothing to
    pre-filter by) and global_reliance (a branch-NAME allowlist, not a
    corporation set, so it can't be expressed this way)."""
    corps = _CORPS_BY_GROUP.get(scope_group)
    return list(corps) if corps else None


def branch_in_scope(branch_name: str, corporations: Union[str, list, None], scope_group: Optional[str]) -> bool:
    """Whether a branch belongs to scope_group, given its name and the
    corporation(s) tied to it (a single string for one branch account, or a
    list for a Branches_Index doc, which can accumulate more than one over
    time). Global Reliance is a named branch allowlist WITHIN Group 1's
    corporations, not a corporation set of its own, so it's matched by
    branch name instead of corporation."""
    if scope_group is None:
        return True
    if scope_group == "global_reliance":
        return (branch_name or "").strip().upper() in _GLOBAL_RELIANCE_BRANCHES_UPPER
    corp_list = corporations if isinstance(corporations, (list, set, tuple)) else [corporations]
    return any(resolve_branch_group_key(c) == scope_group for c in corp_list if c)
