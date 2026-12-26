"""
Branch login account management (Users_db collection) - lets group-scoped
admins create new branch accounts and disable ones for closed branches,
without needing direct Firestore/Tkinter access. Scoped the same way branch
visibility already is elsewhere (uploads.py, branches.py): an admin only
sees/manages accounts whose corporation resolves to their own group; super
admins see and manage every account.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from firebase_admin.firestore import FieldFilter

from app.firebase import db
from app.auth import require_admin
from app.audit import log_event
from app.group_keys import admin_scope_group, branch_in_scope, corps_for_group
from app.password_utils import hash_password
from app.corporations_data import group1_corporations, group2_corporations, group3_corporations

router = APIRouter(prefix="/branch-accounts", tags=["branch-accounts"])

_CORPORATIONS_BY_GROUP = {
    "group1": group1_corporations,
    "group2": group2_corporations,
    "group3": group3_corporations,
    # Global Reliance branches sit within Group 1's corporations (see
    # corporations_data.py) - there's no separate corporation set for it,
    # so offer the same list here. The actual scope check below is by
    # branch name, not corporation, so this is only for the dropdown.
    "global_reliance": group1_corporations,
}


class BranchAccount(BaseModel):
    doc_id: str
    username: str
    branch: str
    corporations: str
    disabled: bool = False


class BranchAccountCreateRequest(BaseModel):
    password: str
    branch: str
    corporations: str


class BranchAccountUpdateRequest(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    branch: Optional[str] = None
    corporations: Optional[str] = None
    disabled: Optional[bool] = None


@router.get("/corporations", response_model=list[str])
def list_scoped_corporations(current_user: dict = Depends(require_admin)):
    """Corporation names valid for the current admin's group - lets the new-
    account form offer a dropdown instead of free text, so a typo can't put
    an account in the wrong group's scope."""
    scope_group = admin_scope_group(current_user)
    if scope_group is None:
        names = set().union(*_CORPORATIONS_BY_GROUP.values())
    else:
        names = _CORPORATIONS_BY_GROUP.get(scope_group, set())
    return sorted(names)


@router.get("", response_model=list[BranchAccount])
def list_branch_accounts(current_user: dict = Depends(require_admin)):
    scope_group = admin_scope_group(current_user)

    # corp_prefilter narrows the Firestore read itself for a group-scoped
    # admin (group1/2/3), instead of streaming every branch account in the
    # company and discarding most of them in Python - branch_in_scope()
    # below is still the real authorization check either way. None for
    # super_admin (unscoped) and global_reliance (a branch-NAME allowlist,
    # not a corporation set), which both still need the full stream.
    query = db.collection("Users_db")
    corp_prefilter = corps_for_group(scope_group)
    if corp_prefilter:
        query = query.where(filter=FieldFilter("corporations", "in", corp_prefilter))

    out = []
    for doc in query.stream():
        data = doc.to_dict() or {}
        branch = data.get("branch", "")
        corp = data.get("corporations", "")
        if not branch_in_scope(branch, corp, scope_group):
            continue
        out.append(BranchAccount(
            doc_id=doc.id,
            username=data.get("username", ""),
            branch=branch,
            corporations=corp,
            disabled=data.get("disabled", False),
        ))
    out.sort(key=lambda a: a.branch)
    return out


def _next_branch_username() -> str:
    """Mirrors the Tkinter desktop app's add_user.py get_next_username() so
    both account-creation paths stay on the same usr-NNNNN series instead of
    silently diverging - see the usr-001/usr-002 incident this was added to
    fix, where the web form let an admin type any username they wanted."""
    max_id = 0
    for doc in db.collection("Users_db").stream():
        uname = (doc.to_dict() or {}).get("username", "")
        if uname.startswith("usr-"):
            try:
                max_id = max(max_id, int(uname.split("-")[1]))
            except (ValueError, IndexError):
                continue
    return f"usr-{max_id + 1:05d}"


@router.post("", response_model=BranchAccount)
def create_branch_account(payload: BranchAccountCreateRequest, current_user: dict = Depends(require_admin)):
    branch = payload.branch.strip()
    corporation = payload.corporations.strip()
    if not branch or not corporation:
        raise HTTPException(status_code=400, detail="Branch and corporation are required")
    if not payload.password:
        raise HTTPException(status_code=400, detail="Password is required")

    scope_group = admin_scope_group(current_user)
    if not branch_in_scope(branch, corporation, scope_group):
        raise HTTPException(status_code=403, detail="That branch/corporation is outside your group")

    username = _next_branch_username()

    doc_data = {
        "username": username,
        "password": hash_password(payload.password),
        "branch": branch,
        "corporations": corporation,
        "disabled": False,
    }
    _, doc_ref = db.collection("Users_db").add(doc_data)

    log_event(actor=current_user.get("sub", "unknown"), action="branch_account_created",
              details={"username": username, "branch": branch, "corporations": corporation})

    return BranchAccount(doc_id=doc_ref.id, username=username, branch=branch, corporations=corporation, disabled=False)


@router.patch("/{doc_id}", response_model=BranchAccount)
def update_branch_account(
    doc_id: str, payload: BranchAccountUpdateRequest, current_user: dict = Depends(require_admin)
):
    ref = db.collection("Users_db").document(doc_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Branch account not found")
    data = snap.to_dict() or {}

    scope_group = admin_scope_group(current_user)
    if not branch_in_scope(data.get("branch", ""), data.get("corporations", ""), scope_group):
        raise HTTPException(status_code=403, detail="That account is outside your group")

    updates = {}
    if payload.username is not None:
        new_username = payload.username.strip()
        if not new_username:
            raise HTTPException(status_code=400, detail="Username cannot be empty")
        if new_username != data.get("username"):
            clash = list(db.collection("Users_db").where("username", "==", new_username).stream())
            if clash:
                raise HTTPException(status_code=409, detail=f"Username '{new_username}' already exists")
        updates["username"] = new_username
    if payload.password is not None and payload.password != "":
        # Plaintext, matching the existing record - not hashed like a brand
        # new account's password (see create_branch_account above), because
        # this is an EXISTING branch account that may still log into the
        # frozen Tkinter app, which can only ever do a plaintext
        # comparison. Hashing a reset password here would lock that branch
        # out of Tkinter.
        updates["password"] = payload.password
    if payload.branch is not None:
        new_branch = payload.branch.strip()
        if not new_branch:
            raise HTTPException(status_code=400, detail="Branch cannot be empty")
        updates["branch"] = new_branch
    if payload.corporations is not None:
        new_corp = payload.corporations.strip()
        if not new_corp:
            raise HTTPException(status_code=400, detail="Corporation cannot be empty")
        updates["corporations"] = new_corp

    # If branch or corporation changed, re-check the EFFECTIVE (post-update)
    # combination too - otherwise an admin could move an account they own
    # into a branch/corporation outside their own group.
    if "branch" in updates or "corporations" in updates:
        effective_branch = updates.get("branch", data.get("branch", ""))
        effective_corp = updates.get("corporations", data.get("corporations", ""))
        if not branch_in_scope(effective_branch, effective_corp, scope_group):
            raise HTTPException(status_code=403, detail="That branch/corporation is outside your group")

    if payload.disabled is not None:
        updates["disabled"] = payload.disabled

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")

    ref.update(updates)

    log_event(actor=current_user.get("sub", "unknown"), action="branch_account_updated",
              details={
                  "doc_id": doc_id,
                  "username": updates.get("username", data.get("username")),
                  "branch": updates.get("branch", data.get("branch")),
                  "changes": {k: v for k, v in updates.items() if k != "password"},
              })

    merged = {**data, **updates}
    return BranchAccount(
        doc_id=doc_id,
        username=merged.get("username", ""),
        branch=merged.get("branch", ""),
        corporations=merged.get("corporations", ""),
        disabled=merged.get("disabled", False),
    )


@router.delete("/{doc_id}")
def delete_branch_account(doc_id: str, current_user: dict = Depends(require_admin)):
    ref = db.collection("Users_db").document(doc_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Branch account not found")
    data = snap.to_dict() or {}

    scope_group = admin_scope_group(current_user)
    if not branch_in_scope(data.get("branch", ""), data.get("corporations", ""), scope_group):
        raise HTTPException(status_code=403, detail="That account is outside your group")

    username = data.get("username", "")
    ref.delete()

    log_event(actor=current_user.get("sub", "unknown"), action="branch_account_deleted",
              details={"doc_id": doc_id, "username": username})

    return {"success": True, "message": f"Deleted branch account '{username}'"}
