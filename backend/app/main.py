import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from jose import jwt, JWTError

from app.auth import CSRF_CLAIM, JWT_ALGORITHM, JWT_SECRET, get_token_from_request
from app.limiter import limiter
from app import routes_auth, routes_audit, admins, branch_accounts, transaction_types, branches, uploads, memos, reports, head_office, delete_requests, deleted_uploads, cash_management, site_theme

# FastAPI's default /docs, /redoc and /openapi.json are unauthenticated by
# design - fine for a public API, not for this internal admin tool (they
# hand anyone the full route/parameter/schema map with no login at all).
# Off unless explicitly opted into (e.g. for local dev).
_DOCS_ENABLED = os.environ.get("ENABLE_API_DOCS") == "1"
app = FastAPI(
    title="RMS API",
    version="0.1.0",
    docs_url="/docs" if _DOCS_ENABLED else None,
    redoc_url="/redoc" if _DOCS_ENABLED else None,
    openapi_url="/openapi.json" if _DOCS_ENABLED else None,
)

# Per-IP request throttling. Note this is per Cloud Run INSTANCE (in-memory
# storage, no shared backing store) - under autoscaling the effective limit
# multiplies by however many instances are up, so this is defense-in-depth
# alongside the Cloud Run max-instances cap, not a substitute for it.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Reject oversized bodies by their declared Content-Length before any
# multipart/form parsing happens, so a flood of huge uploads can't burn
# compute/memory just getting parsed before the route's own size check runs.
MAX_BODY_SIZE = 55 * 1024 * 1024  # 50MB file + multipart overhead


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_BODY_SIZE:
        return JSONResponse(status_code=413, content={"detail": "Request body too large"})
    return await call_next(request)


# CSRF check. The auth cookie is SameSite=None (required for the
# cross-origin Vercel <-> Cloud Run setup), which means browsers attach it
# automatically even on a request triggered by another site - exactly what
# CSRF exploits. Mitigation: a csrf value lives INSIDE the JWT itself (not
# a separate cookie - a cookie set by the backend's origin isn't readable
# by JS on the frontend's different origin anyway). The backend decodes
# its own cookie here and checks the header matches the claim already
# inside it; a forged cross-site request has no way to know that value.
CSRF_EXEMPT_PATHS = {"/auth/login"}


@app.middleware("http")
async def check_csrf(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path not in CSRF_EXEMPT_PATHS:
        token = get_token_from_request(request)
        if token:
            try:
                payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            except JWTError:
                payload = None
            expected = payload.get(CSRF_CLAIM) if payload else None
            header_token = request.headers.get("X-CSRF-Token")
            if expected and header_token != expected:
                return JSONResponse(status_code=403, content={"detail": "CSRF token missing or invalid"})
    return await call_next(request)

# Dev: allow the local React dev server (Vite default) and any localhost port.
# Tighten this to the real deployed frontend origin(s) before going to prod.
allowed_origins = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Content-Length isn't in the CORS default-safelisted response headers,
    # so without this the browser can't read it off the download-zip
    # response - needed for axios's onDownloadProgress to show a real
    # percentage instead of an indeterminate spinner.
    expose_headers=["Content-Length"],
)

app.include_router(routes_auth.router)
app.include_router(routes_audit.router)
app.include_router(admins.router)
app.include_router(branch_accounts.router)
app.include_router(transaction_types.router)
app.include_router(branches.router)
app.include_router(uploads.router)
app.include_router(memos.router)
app.include_router(reports.router)
app.include_router(head_office.router)
app.include_router(delete_requests.router)
app.include_router(deleted_uploads.router)
app.include_router(cash_management.router)
app.include_router(site_theme.router)


@app.get("/health")
def health():
    return {"status": "ok"}
