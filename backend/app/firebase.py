"""
Firebase Admin SDK initialization for the API backend.

Local dev: uses backend/serviceAccountKey.json (same project as the desktop
app, gitignored by filename everywhere in the repo).

Deployed (Cloud Run): set USE_APPLICATION_DEFAULT_CREDENTIALS=1 and omit the
key file entirely - Cloud Run can run under a Google-managed service account
natively, which is strictly more secure than shipping a key file at all (the
whole reason the desktop app's bundled serviceAccountKey.json has been a
standing risk - every installed .exe has had full admin access to the entire
database and storage bucket, not just its own branch's data).
"""
import os
import firebase_admin
from firebase_admin import credentials, firestore, storage as firebase_storage

_USE_ADC = os.environ.get("USE_APPLICATION_DEFAULT_CREDENTIALS") == "1"
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_KEY_PATH = os.path.join(_BACKEND_DIR, "serviceAccountKey.json")

if not firebase_admin._apps:
    if _USE_ADC:
        cred = credentials.ApplicationDefault()
    else:
        cred = credentials.Certificate(_KEY_PATH)

    firebase_admin.initialize_app(cred, {
        "storageBucket": "records-management-faffa.firebasestorage.app"
    })

db = firestore.client()
bucket = firebase_storage.bucket()

_signing_credentials = None


def get_signing_credentials():
    """V4 signed URLs (see uploads.py's /signed-url) need a credentials
    object that can actually sign bytes locally. Under ApplicationDefault()
    on Cloud Run, the ambient credentials are a bare bearer token with no
    private key - blob.generate_signed_url() raises
    "you need a private key to sign credentials" immediately in that case,
    regardless of IAM permissions, unless it's explicitly handed
    impersonated credentials that sign via the IAM signBlob API instead
    (that's what roles/iam.serviceAccountTokenCreator on the service
    account - granted on itself - is actually for). Local dev's
    Certificate() credentials already have a real private key and sign
    directly, so this returns None there and generate_signed_url() just
    uses its default credentials as before."""
    global _signing_credentials
    if not _USE_ADC:
        return None
    if _signing_credentials is None:
        import google.auth
        from google.auth import impersonated_credentials
        from google.auth.transport import requests as google_requests

        source_credentials, _ = google.auth.default()
        source_credentials.refresh(google_requests.Request())
        _signing_credentials = impersonated_credentials.Credentials(
            source_credentials=source_credentials,
            target_principal=source_credentials.service_account_email,
            target_scopes=[],
            lifetime=3600,
        )
    return _signing_credentials
