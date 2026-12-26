"""
Small preview photos for the grid view of Branch Uploads.

A preview is made the first time somebody looks at a record in the grid, then
kept in Storage and reused, so old photos need no conversion job and photos
nobody browses cost nothing. Previews are served through the API with the same
permission checks as the record; they are never given a public link.
"""
import io
import logging
import threading
from typing import Optional

from google.api_core.exceptions import NotFound
from PIL import Image, ImageOps

from app.firebase import bucket

logger = logging.getLogger(__name__)

PREVIEW_CONTENT_TYPE = "image/webp"
MAX_SIZE = (480, 640)
QUALITY = 70
# Same ceiling as uploads; anything larger was never a photo from a branch.
MAX_SOURCE_BYTES = 50 * 1024 * 1024
MAX_SOURCE_PIXELS = 60_000_000

# A grid page asks for ten previews at once. Decoding large photos side by side
# could run a small Cloud Run instance out of memory, so only two at a time.
_making = threading.BoundedSemaphore(2)


def _preview_blob(doc_id: str):
    return bucket.blob(f"_previews/{doc_id}.webp")


def _shrink(source: bytes) -> bytes:
    with Image.open(io.BytesIO(source)) as img:
        if img.width * img.height > MAX_SOURCE_PIXELS:
            raise ValueError("photo is too large to preview")
        # JPEGs can be decoded at a reduced size, which saves most of the
        # memory and time. Other formats ignore this.
        img.draft("RGB", MAX_SIZE)
        small = ImageOps.exif_transpose(img).convert("RGB")
    small.thumbnail(MAX_SIZE)
    out = io.BytesIO()
    small.save(out, "WEBP", quality=QUALITY)
    return out.getvalue()


def get_preview(doc_id: str, storage_path: Optional[str]) -> Optional[bytes]:
    """The preview's bytes, made now if needed. None when the photo is missing
    or is a format that can't be shrunk (HEIC, for example)."""
    preview = _preview_blob(doc_id)
    try:
        return preview.download_as_bytes()
    except NotFound:
        pass

    if not storage_path:
        return None
    with _making:
        try:
            source = bucket.get_blob(storage_path)
            if source is None or (source.size or 0) > MAX_SOURCE_BYTES:
                return None
            content = _shrink(source.download_as_bytes())
        except Exception as exc:
            logger.warning("No preview for upload %s: %s", doc_id, type(exc).__name__)
            return None

    try:
        preview.upload_from_string(content, content_type=PREVIEW_CONTENT_TYPE)
    except Exception as exc:
        # Still show it; it will be made again next time.
        logger.warning("Preview for upload %s was not saved: %s", doc_id, type(exc).__name__)
    return content


def delete_preview(doc_id: str) -> None:
    """Call when a record is deleted. Most records never had a preview."""
    try:
        _preview_blob(doc_id).delete()
    except NotFound:
        pass
    except Exception as exc:
        logger.warning("Preview for upload %s was not deleted: %s", doc_id, type(exc).__name__)
