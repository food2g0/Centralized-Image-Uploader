"""
Delegated login against ORS (Operation Report System) - lets a branch's
ORS account log into RMS directly, instead of needing a separate RMS-only
account for the same branch.

Scope: branch ("user" role) ORS accounts only, for now. ORS's admin /
compliance / treasury / super_admin accounts have no usable group-
membership data to map onto RMS's group-scoped admin dashboard - checked
directly against ORS's live database: os_group is null for all but 3 of
ORS's 40 admin accounts, and those 3 non-null values turn out to be
people's names, not group tags. Mapping those roles into RMS would mean
either guessing a group (exactly what branch_in_scope()/resolve_branch_
group_key() elsewhere in this codebase are built to never do) or granting
blanket super-admin access to every one of those accounts - neither is
acceptable, so admin-type ORS roles stay RMS-local-only until ORS can
supply real group info.

Mirrors D:\\PMS\\backend\\ors_client.py's ors_login() - a cousin project's
already-proven pattern for calling ORS's own production login endpoint
externally. PMS tried going further than this once (full login
delegation for branch accounts) and reverted it - see that file's and
backend/routes/auth.py's docstrings - not because the branch case doesn't
work, but because it also tried routing through for ORS's other roles,
which share the exact same "no per-account identity to delegate" problem
documented above. The branch case alone (which is all this does) doesn't
have that problem: ORS's branch accounts and RMS's branch accounts are
both already one-shared-login-per-branch, not per-employee, so nothing is
lost by delegating that one account type.
"""
import difflib
import os
from dataclasses import dataclass
from typing import Optional

import requests

from app.cache import TTLCache
from app.corporations_data import group1_corporations, group2_corporations, group3_corporations
from app.firebase import db

ORS_API_URL = os.environ.get("ORS_API_URL", "https://api.operation-report-system.online")
ORS_HTTP_TIMEOUT_SECONDS = 8

# Branches_Index doc IDs are the branch name itself (see uploads.py's
# create_upload), so two differently-cased strings for the same real branch
# silently create two separate branches rather than erroring. Confirmed
# against the live DB: "AGOO"/"Agoo", "CM DANAO"/"Cm Danao", "GUIMBA"/
# "Guimba" etc. already exist as case-only duplicate pairs. Cached briefly
# (same TTL-cache pattern as branches.py, not imported directly from there
# to avoid a circular import - branches.py already imports app.auth) since
# this runs on every ORS-delegated login, not just branch-admin pages.
_existing_branches_cache: TTLCache[list[str]] = TTLCache(ttl_seconds=120)


def _existing_branch_names() -> list[str]:
    def fetch() -> list[str]:
        return [doc.id for doc in db.collection("Branches_Index").stream()]

    return _existing_branches_cache.get_or_set(fetch)


def resolve_existing_branch_name(ors_branch: str) -> str:
    """Case/whitespace-insensitive match against RMS's existing branches -
    deliberately NOT fuzzy-matched like resolve_short_corporation_name
    below: branches commonly have real numbered variants ("Baler 1" vs
    "Baler 2", "Marilao 1" vs "Marilao 3"), so a fuzzy match risks silently
    merging two genuinely different branches. An exact case-insensitive
    match only fixes the confirmed problem (ORS's casing differing from
    RMS's) without that risk. No confident match -> returns the original
    string unchanged, so a genuinely new branch still gets created as
    before."""
    normalized = " ".join(ors_branch.split()).lower()
    for existing in _existing_branch_names():
        if " ".join(existing.split()).lower() == normalized:
            return existing
    return ors_branch

_ALL_SHORT_CORPORATIONS = sorted(group1_corporations | group2_corporations | group3_corporations)

# ORS stores full legal names ("MAXI-WEALTH PAWNSHOP INC."); RMS's own
# group1/2/3 sets use short names ("MAXI-WEALTH"). Stripping the common
# corporate-entity suffixes gets most of the way there; get_close_matches
# (stdlib, no new dependency) tolerates the odd typo in ORS's own data
# (confirmed empirically against the live database: "ALLEXITE JEWELRY
# PAWNSHOP INC." vs the correct "ALEXITE JEWELRY PAWNSHOP INC.") without
# being so loose it risks matching the wrong corporation - cutoff=0.75
# with n=1 only returns a match when it's a single, confident one;
# anything murkier returns no match at all, never a guess between two
# plausible candidates.
_SUFFIXES_TO_STRIP = [
    "MANAGEMENT & HOLDINGS CORP.", "JEWELRY AND PAWNSHOP INC.", "JEWELRY PAWNSHOP INC.",
    "PAWNSHOP INC.", "PAWNSHOP", "INC.", "CORP.",
]


def _normalize_corp_name(name: str) -> str:
    n = (name or "").strip().upper()
    for suffix in _SUFFIXES_TO_STRIP:
        if n.endswith(suffix):
            n = n[: -len(suffix)].strip()
            break
    n = n.rstrip(" .&")
    # Some short names carry a parenthetical jewelry-line marker
    # ("ALEXITE (J)") that ORS's full legal name has no equivalent of -
    # strip it from EITHER side so they compare on the same base name
    # instead of silently failing to match only on the short-name side.
    if n.endswith(")") and "(" in n:
        n = n[: n.rindex("(")].strip()
    return n


def resolve_short_corporation_name(ors_corporation: str) -> Optional[str]:
    """ORS's full legal corporation name -> RMS's short name, or None if
    there's no confident match."""
    normalized = _normalize_corp_name(ors_corporation)
    if not normalized:
        return None
    normalized_to_short = {_normalize_corp_name(c): c for c in _ALL_SHORT_CORPORATIONS}
    if normalized in normalized_to_short:
        return normalized_to_short[normalized]
    matches = difflib.get_close_matches(normalized, list(normalized_to_short.keys()), n=1, cutoff=0.75)
    return normalized_to_short[matches[0]] if matches else None


@dataclass
class OrsLoginResult:
    ok: bool
    error: str = ""
    role: str = ""
    branch: str = ""
    corporation: str = ""
    full_name: str = ""


def ors_login(username: str, password: str) -> OrsLoginResult:
    """Attempt to log into ORS with the given credentials. ok=False for bad
    credentials, a role other than "user" (branch), an unresolvable
    corporation, or if ORS can't be reached - the caller (app/auth.py)
    falls back to RMS's own local account check in every ok=False case."""
    if not ORS_API_URL:
        return OrsLoginResult(ok=False, error="ORS integration is not configured")

    try:
        response = requests.post(
            f"{ORS_API_URL}/api/auth/login",
            json={"username": username, "password": password},
            timeout=ORS_HTTP_TIMEOUT_SECONDS,
        )
    except requests.RequestException as e:
        return OrsLoginResult(ok=False, error=f"Could not reach ORS: {e}")

    if response.status_code != 200:
        return OrsLoginResult(ok=False, error=f"ORS login rejected ({response.status_code})")

    try:
        data = response.json()
    except ValueError:
        return OrsLoginResult(ok=False, error="ORS returned an unexpected response")

    role = data.get("role", "")
    if role != "user":
        return OrsLoginResult(ok=False, error=f"ORS role '{role}' is not yet supported for RMS login")

    branch = (data.get("branch") or "").strip()
    raw_corp = (data.get("corporation") or "").strip()
    if not branch or not raw_corp:
        return OrsLoginResult(ok=False, error="ORS account is missing branch/corporation")

    resolved_corp = resolve_short_corporation_name(raw_corp)
    if not resolved_corp:
        return OrsLoginResult(
            ok=False, error=f"Could not resolve ORS corporation '{raw_corp}' to a known RMS corporation"
        )

    return OrsLoginResult(
        ok=True,
        role=role,
        branch=resolve_existing_branch_name(branch),
        corporation=resolved_corp,
        full_name=(data.get("full_name") or "").strip(),
    )
