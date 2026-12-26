"""
Auth: login against the SAME Firestore collections the Tkinter app already
uses (Admin, Users_db, Head_Office_USR), issuing a JWT on success.

Delegated login against ORS (see app/ors_auth_client.py) used to be tried
as a last-resort fallback for branch accounts with no RMS-local account of
their own. Turned off (not deleted - ors_auth_client.py is kept in case
this is revisited) after it caused case-duplicate branches (see
merge_duplicate_branches.py) and confusing login failures for ORS accounts
that don't map cleanly onto an RMS branch/corporation (e.g. ORS's "Head
Office" pseudo-branch). Branches without an RMS account now need one
created via Branch Accounts, same as any other branch - no account, from
either system, implicitly works in RMS.

Passwords are hashed (bcrypt) via app/password_utils.py for any NEW account
(see admins.py/branch_accounts.py) going forward. Login still accepts
legacy plaintext too, for every account that existed before this fix, but
deliberately never rewrites a plaintext match to a hash - Tkinter is frozen
(no more builds, see CLAUDE.md/project memory) and can only ever do a
plaintext comparison, so upgrading an existing account's password here
would lock that person out of Tkinter the next time they used it.
"""
import os
import secrets
import datetime
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from jose import jwt, JWTError

from app.firebase import db
from app.password_utils import verify_password

# In production (Cloud Run), set JWT_SECRET as a real secret. This dev
# fallback is fine for local-only use but must never ship as-is.
JWT_SECRET = os.environ.get("JWT_SECRET", "dev-only-insecure-secret-change-me")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 12

# The session lives in an httpOnly cookie (JS can't read it, so an XSS
# payload can't steal it) instead of being handed to the frontend to store
# in localStorage/sessionStorage. Since frontend (Vercel) and backend
# (Cloud Run) are different origins, this cookie is SameSite=None, which
# means it's sent cross-site automatically - exactly what CSRF exploits.
# Mitigation: a CSRF value is embedded as a claim INSIDE the JWT itself
# (not a separate cookie - a cookie set by the backend's origin can't be
# read by JS running on the frontend's different origin anyway, which was
# the bug in an earlier version of this). The backend hands that value to
# the frontend once, in the login/me JSON response body, and the frontend
# echoes it back as a header on every mutating request; main.py's
# middleware decodes the request's own cookie and checks the header
# matches the claim already inside it.
COOKIE_NAME = "rms_token"
CSRF_CLAIM = "csrf"


def create_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def _check_login(collection: str, username: str, password: str) -> Optional[dict]:
    """Shared by all three account types: match by username only (password
    can no longer be an exact-match query filter once some records are
    hashed and some aren't), then verify in Python - accepts either a
    bcrypt hash (new accounts) or legacy plaintext (every account that
    existed before this fix). Deliberately does NOT rewrite a legacy
    plaintext match to a hash: Tkinter is frozen (no more builds) and can
    only ever do a plaintext comparison, so silently hashing an existing
    account's password here would lock that person out of Tkinter the next
    time they used it, even though nothing about their account changed on
    their end. Only brand-new accounts (created via the web, hashed from
    creation - see admins.py/branch_accounts.py) are web-only by design."""
    docs = db.collection(collection).where("username", "==", username).stream()
    for doc in docs:
        data = doc.to_dict()
        stored = data.get("password", "")
        if not verify_password(stored, password):
            continue
        data["doc_id"] = doc.id
        return data
    return None


def _check_admin_login(username: str, password: str) -> Optional[dict]:
    return _check_login("Admin", username, password)


def _check_user_login(username: str, password: str) -> Optional[dict]:
    return _check_login("Users_db", username, password)


def _check_head_office_login(username: str, password: str) -> Optional[dict]:
    return _check_login("Head_Office_USR", username, password)


def authenticate(username: str, password: str) -> dict:
    """Mirrors login_gui.py's routing: Admin -> Head Office -> Branch user.
    Returns a dict with user_type plus whatever fields that account has."""
    admin_data = _check_admin_login(username, password)
    if admin_data:
        role = (admin_data.get("role") or "").lower()
        user_type = "supervisor" if role == "supervisor" else "admin"
        return {
            "user_type": user_type,
            "username": admin_data.get("username"),
            "group": admin_data.get("group"),
            "brand": admin_data.get("brand", "Brand A"),
            "role": admin_data.get("role"),
            "display_name": admin_data.get("display_name"),
            "doc_id": admin_data.get("doc_id"),
        }

    head_office_data = _check_head_office_login(username, password)
    if head_office_data:
        role = (head_office_data.get("role") or "").lower()
        if role == "super_admin":
            user_type = "super_admin"
        elif role == "nda":
            user_type = "nda"
        else:
            user_type = "head_office"
        return {
            "user_type": user_type,
            "username": head_office_data.get("username"),
            "department": head_office_data.get("department"),
            "role": head_office_data.get("role"),
            "doc_id": head_office_data.get("doc_id"),
        }

    user_data = _check_user_login(username, password)
    if user_data:
        if user_data.get("disabled"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This branch account has been disabled. Contact your admin.",
            )
        return {
            "user_type": "branch",
            "username": user_data.get("username"),
            "branch": user_data.get("branch"),
            "corporations": user_data.get("corporations"),
            "doc_id": user_data.get("doc_id"),
        }

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")


def create_access_token(claims: dict) -> str:
    to_encode = claims.copy()
    expire = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode["exp"] = expire
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_token_from_request(request: Request) -> Optional[str]:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[len("Bearer "):]
    return token


def get_current_user(request: Request) -> dict:
    # Cookie is the real path (browser sends it automatically). Authorization
    # header fallback is kept only for direct API testing (curl/Postman),
    # since the frontend no longer sends one.
    token = get_token_from_request(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")


def require_super_admin(user: dict = Depends(get_current_user)) -> dict:
    if user.get("user_type") != "super_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Super Admin access required")
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user.get("user_type") not in ("admin", "supervisor", "super_admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user


def require_supervisor(user: dict = Depends(get_current_user)) -> dict:
    """Gate for actions that actually delete an upload (direct delete, and
    the final step of the delete-request pipeline) - plain "admin" accounts
    can review/forward a delete request but can no longer perform the
    delete itself, per the branch -> admin review -> supervisor delete
    workflow."""
    if user.get("user_type") not in ("supervisor", "super_admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Supervisor access required")
    return user


def require_delete_reviewer(user: dict = Depends(get_current_user)) -> dict:
    """Gate for the review step of the delete-request pipeline. Deliberately
    narrower than require_admin: a supervisor account can access the admin
    dashboard generally, but reviewing and finalizing a delete are supposed
    to be two different people's job in this workflow, so supervisor is
    excluded here even though it's allowed by require_admin."""
    if user.get("user_type") not in ("admin", "super_admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user
