import os
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from jose import jwt, JWTError

from app.auth import (
    authenticate,
    create_access_token,
    create_csrf_token,
    get_current_user,
    get_token_from_request,
    ACCESS_TOKEN_EXPIRE_HOURS,
    COOKIE_NAME,
    CSRF_CLAIM,
    JWT_ALGORITHM,
    JWT_SECRET,
)
from app.audit import log_event
from app.limiter import limiter
from app.models import LoginRequest, LoginResponse

# IT Ticket Desk SSO bridge - lets a branch/admin account already signed
# into RMS open the separate IT-Ticket system (a different codebase/
# deployment) without hitting its login page a second time. Deliberately a
# SEPARATE secret from JWT_SECRET: this token only ever needs to cross one
# network hop (RMS backend -> IT-Ticket backend, via a browser redirect),
# so it's scoped narrowly and short-lived rather than reusing the
# long-lived main session secret. Both env vars must be set to matching
# values on IT-Ticket's side (IT_TICKET_SSO_SECRET) for this to work; until
# then the endpoint below returns 503 rather than silently signing tokens
# nothing can verify.
IT_TICKET_URL = os.environ.get("IT_TICKET_URL", "")
IT_TICKET_SSO_SECRET = os.environ.get("IT_TICKET_SSO_SECRET", "")
IT_TICKET_SSO_TOKEN_TTL_SECONDS = 60


def _login_event_details(user: dict) -> dict:
    """branch/corporations are included (when present, i.e. a branch
    account) so the Audit Trail can later scope branch login/logout
    entries to the viewing admin's own group - the account's branch/corp
    is otherwise unknown from a plain actor username."""
    details = {"user_type": user.get("user_type")}
    if user.get("branch"):
        details["branch"] = user["branch"]
    if user.get("corporations"):
        details["corporations"] = user["corporations"]
    return details

router = APIRouter(prefix="/auth", tags=["auth"])

# The frontend never calls Cloud Run directly anymore - Vercel rewrites
# /api/* to this backend (see frontend/vercel.json), and the local Vite
# dev server does the same for npm run dev (see vite.config.ts), so the
# browser only ever sees one origin and this cookie is genuinely
# first-party. SameSite=None used to be required here (Vercel vs Cloud Run
# were different origins), but that made browsers treat the cookie as a
# third-party cookie - Chrome's incognito mode (and, increasingly,
# standard mode as third-party cookies get phased out generally) was
# silently refusing to store it, which looked like "login succeeds, then
# immediately bounces back to the login page" once /auth/me found no
# cookie to send. SameSite=Lax doesn't have that problem for a same-origin
# cookie. Secure stays unconditional: Cloud Run is HTTPS-only in
# production, and Chromium/Firefox both treat http://localhost as a secure
# context for cookie purposes, so local dev still works.
COOKIE_KWARGS = {"httponly": True, "secure": True, "samesite": "lax", "path": "/"}


@router.post("/login", response_model=LoginResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, response: Response):
    user = authenticate(payload.username, payload.password)
    csrf_token = create_csrf_token()

    claims = {
        "sub": user["username"],
        "user_type": user["user_type"],
        CSRF_CLAIM: csrf_token,
    }
    # corporations was missing here before - uploads.py's branch
    # authorization check (corporation == current_user.get("corporations"))
    # would have silently failed for every real branch login, since the
    # claim was never present to match against.
    for key in ("group", "brand", "role", "department", "branch", "corporations", "display_name"):
        if user.get(key) is not None:
            claims[key] = user[key]

    token = create_access_token(claims)

    # remember=False -> session cookie (no max_age, browser drops it on
    # close). remember=True -> persists up to the JWT's own expiry.
    max_age = ACCESS_TOKEN_EXPIRE_HOURS * 3600 if payload.remember else None
    response.set_cookie(key=COOKIE_NAME, value=token, max_age=max_age, **COOKIE_KWARGS)

    log_event(
        actor=user["username"],
        action="login",
        details=_login_event_details(user),
        brand=user.get("brand"),
    )

    return LoginResponse(user=user, csrf_token=csrf_token)


@router.post("/logout")
def logout(request: Request, response: Response):
    # JS can't clear an httpOnly cookie itself - this is why sign-out has to
    # be a real API call now instead of just wiping client-side storage.
    # delete_cookie's attributes (secure/samesite/path) must match how the
    # cookie was originally set, or browsers may not actually remove it.
    response.delete_cookie(key=COOKIE_NAME, httponly=True, secure=True, samesite="lax", path="/")

    # Audit logging is best-effort here, not a hard requirement for logout
    # to succeed - an expired/invalid/missing token still has to be able to
    # clear its cookie, there's just nothing meaningful to attribute an
    # audit entry to in that case.
    token = get_token_from_request(request)
    if token:
        try:
            claims = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            log_event(
                actor=claims.get("sub", "unknown"),
                action="logout",
                details=_login_event_details({
                    "user_type": claims.get("user_type"),
                    "branch": claims.get("branch"),
                    "corporations": claims.get("corporations"),
                }),
                brand=claims.get("brand"),
            )
        except JWTError:
            pass

    return {"success": True}


def _it_ticket_identity(user: dict) -> dict:
    """Map an RMS session's claims to what IT-Ticket's /api/sso/rms route
    needs to find (or, on a first visit, create) a matching account there.
    A branch account maps to IT-Ticket's "Branch Staff" role, keyed on the
    branch name - mirrors how ORS and RMS already treat a branch as one
    shared login rather than per-employee (see ors_auth_client.py). Every
    other RMS account type (admin/supervisor/super_admin/head_office/nda)
    maps to "Head Office Employee" - submit-and-view-your-own-tickets only,
    since having an RMS login grants no IT-Ticket staff privileges by
    itself; anyone who already has a real IT Department/Super Admin
    IT-Ticket account under the same username keeps using that one
    instead (IT-Ticket's /api/sso/rms route checks for an existing account
    before creating anything)."""
    username = user.get("sub") or user.get("username") or ""
    if user.get("user_type") == "branch":
        branch = user.get("branch") or username
        return {"username": username, "full_name": branch, "role": "Branch Staff", "location": branch}
    full_name = user.get("display_name") or username
    return {"username": username, "full_name": full_name, "role": "Head Office Employee", "location": "RMS"}


@router.get("/it-ticket-sso")
@limiter.limit("20/minute")
def it_ticket_sso(request: Request, current_user: dict = Depends(get_current_user)):
    if not IT_TICKET_URL or not IT_TICKET_SSO_SECRET:
        raise HTTPException(status_code=503, detail="IT Ticket Desk is not configured yet.")
    identity = _it_ticket_identity(current_user)
    if not identity["username"]:
        raise HTTPException(status_code=400, detail="Your session has no username to hand off.")
    now = int(time.time())
    claims = {**identity, "iat": now, "exp": now + IT_TICKET_SSO_TOKEN_TTL_SECONDS}
    token = jwt.encode(claims, IT_TICKET_SSO_SECRET, algorithm=JWT_ALGORITHM)
    return {
        "redirect_url": f"{IT_TICKET_URL.rstrip('/')}/api/sso/rms?token={token}",
        "label": identity["full_name"],
    }


@router.get("/me", response_model=LoginResponse)
def me(current_user: dict = Depends(get_current_user)):
    # What the frontend calls on load to verify the session cookie is still
    # valid, since it can no longer just check its own storage for a token.
    # Reshape the JWT claims (which use "sub") to match the "username"-keyed
    # shape /login returns, so the frontend's User type works either way.
    # Also hands back the csrf claim so the frontend can re-sync its
    # in-memory copy after a fresh page load (it's not persisted client-side).
    csrf_token = current_user.get(CSRF_CLAIM, "")
    user = {k: v for k, v in current_user.items() if k not in ("sub", "exp", CSRF_CLAIM)}
    user["username"] = current_user.get("sub")
    return LoginResponse(user=user, csrf_token=csrf_token)
