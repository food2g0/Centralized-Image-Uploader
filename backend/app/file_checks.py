"""
Shared guardrails for every upload path: which files are accepted, and how many
one branch/account may send per day.

Type checks look at the file's first bytes, not just its name or the
browser-supplied content type, since both of those can be faked. The content
type a file is served with is always decided here, never by the client - an
.html or .svg file served from our storage could run scripts in a visitor's
browser.
"""
import datetime
import os
import re
from typing import Optional

from fastapi import HTTPException
from firebase_admin import firestore

from app.firebase import db

# How many bytes detect_* need from the start of a file.
HEAD_BYTES = 32

# Busiest real branch-day seen (Dec 2026) was 457 photos; typical is 9.
MAX_UPLOADS_PER_DAY = 1000

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".jfif", ".png", ".gif", ".bmp", ".webp",
    ".tif", ".tiff", ".heic", ".heif", ".avif",
}
# What a browser may claim for those. Blank/octet-stream is normal on Windows
# machines that don't know .jfif or .heic; the bytes are checked afterwards.
IMAGE_CONTENT_TYPES = {
    "image/jpeg", "image/jpg", "image/pjpeg", "image/png", "image/x-png", "image/gif",
    "image/bmp", "image/x-bmp", "image/x-ms-bmp", "image/webp", "image/tiff",
    "image/heic", "image/heif", "image/heic-sequence", "image/heif-sequence", "image/avif",
    "application/octet-stream",
}

_OOXML = "application/vnd.openxmlformats-officedocument."
_ZIP = b"PK\x03\x04"
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
# extension -> (required first bytes or None, content type to serve it with)
DOCUMENT_TYPES: dict[str, tuple[Optional[bytes], str]] = {
    ".pdf": (b"%PDF-", "application/pdf"),
    ".docx": (_ZIP, _OOXML + "wordprocessingml.document"),
    ".xlsx": (_ZIP, _OOXML + "spreadsheetml.sheet"),
    ".pptx": (_ZIP, _OOXML + "presentationml.presentation"),
    ".doc": (_OLE, "application/msword"),
    ".xls": (_OLE, "application/vnd.ms-excel"),
    ".ppt": (_OLE, "application/vnd.ms-powerpoint"),
    ".csv": (None, "text/csv"),
    ".txt": (None, "text/plain"),
}

PHOTO_ERROR = "Only photos can be uploaded (JPG, PNG, HEIC and similar)"
DOCUMENT_ERROR = "Only photos, PDF, Word, Excel, PowerPoint, CSV and text files can be uploaded"


def extension(filename: str) -> str:
    return os.path.splitext(filename)[1].lower()


def safe_filename(filename: str) -> str:
    """Just the file's own name: no folders, no control characters."""
    name = re.split(r"[/\\]", filename)[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name[-150:] or "upload"


def detect_image(head: bytes) -> Optional[str]:
    """The image content type these first bytes belong to, or None."""
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if head.startswith(b"BM"):
        return "image/bmp"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"avif", b"avis"):
            return "image/avif"
        if brand in (b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1"):
            return "image/heic"
    return None


def document_content_type(filename: str, head: bytes) -> str:
    """For the office upload paths (Head Office, Cash Management, Memos):
    returns the content type to store, or raises 400 if it isn't allowed."""
    ext = extension(filename)
    if ext in IMAGE_EXTENSIONS:
        found = detect_image(head)
        if found:
            return found
    elif ext in DOCUMENT_TYPES:
        magic, content_type = DOCUMENT_TYPES[ext]
        if magic is None or head.startswith(magic):
            return content_type
    raise HTTPException(status_code=400, detail=DOCUMENT_ERROR)


def use_daily_quota(key: str) -> None:
    """Counts one upload against `key`'s allowance for today (Manila time) and
    raises 429 once it is used up. Kept in Firestore, not in memory, so it holds
    across Cloud Run instances and restarts. One small doc per key, reused daily."""
    manila = datetime.timezone(datetime.timedelta(hours=8))
    today = datetime.datetime.now(manila).date().isoformat()
    ref = db.collection("Upload_Quota").document(key.replace("/", "_"))
    data = ref.get().to_dict() or {}
    if data.get("date") != today:
        ref.set({"date": today, "count": 1})
        return
    if data.get("count", 0) >= MAX_UPLOADS_PER_DAY:
        raise HTTPException(status_code=429, detail="Daily upload limit reached. Please contact your admin.")
    ref.update({"count": firestore.Increment(1)})
