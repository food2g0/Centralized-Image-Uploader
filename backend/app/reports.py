"""
Branch Daily Report - an .xlsx export of one branch's uploads for a single
day, with a small embedded thumbnail per row. New feature (no desktop-app
equivalent existed); used from both the branch and admin dashboards.
"""
import datetime
import io
from typing import Optional

import requests
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from firebase_admin.firestore import FieldFilter
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from PIL import Image as PILImage

from app.firebase import db
from app.auth import get_current_user
from app.audit import log_event
from app.group_keys import admin_brand_allowed, resolve_group_key_for_request
from app.limiter import limiter
from app.ors_client import RMS_TYPE_TO_ORS_FIELD, get_ors_lotes
from app.transaction_types import _visible_names

router = APIRouter(prefix="/reports", tags=["reports"])

MAX_REPORT_ROWS = 1000
# Embedded source resolution is much higher than the cell's display size, so
# zooming in or resizing the image in Excel still looks sharp instead of
# pixelating - only the ON-SCREEN size in the sheet is small.
SOURCE_SIZE = (900, 900)
DISPLAY_SIZE = (150, 150)
JPEG_QUALITY = 85
IMAGE_FETCH_TIMEOUT = 8

COLUMN_HEADERS = ["Transaction Type", "Uploaded By", "Lotes", "Image"]
IMAGE_COL = len(COLUMN_HEADERS)


def _parse_lotes(value) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return 0


def _lotes_per_row(rows: list[dict]) -> list:
    """The Lotes value to count for each row, in the same order as `rows`.

    Lotes are typed once per submission but stored on every photo in it, so
    only a submission's first photo carries the number and the rest get "".
    If a failed upload was retried with a corrected number, the latest one
    wins. Records without an upload_batch_id (saved before it existed) each
    keep their own value."""
    def saved_at(i: int) -> float:
        ts = rows[i].get("timestamp")
        return ts.timestamp() if ts else 0.0

    out = [r.get("palawan_reference", "") for r in rows]
    first_photo: dict[tuple, int] = {}
    for i in sorted(range(len(rows)), key=saved_at):
        batch_id = rows[i].get("upload_batch_id")
        if not batch_id:
            continue
        first = first_photo.setdefault((batch_id, rows[i].get("transaction_type", "")), i)
        if first != i:
            out[first], out[i] = out[i], ""
    return out


def _fetch_upload_rows(branch: str, date: str, brand: str, current_user: dict, cap: int = MAX_REPORT_ROWS) -> list[dict]:
    group_key = resolve_group_key_for_request(current_user, explicit_brand=brand)
    visible_types = set(_visible_names(group_key))

    query = (
        db.collection("Uploaded_Images")
        .where(filter=FieldFilter("branch", "==", branch))
        .where(filter=FieldFilter("date", "==", date))
    )

    rows = []
    for doc in query.stream():
        data = doc.to_dict() or {}
        if data.get("transaction_type", "") not in visible_types:
            continue
        if data.get("brand", "Brand A") != brand:
            continue
        rows.append(data)
        if len(rows) >= cap:
            break
    return rows


def _compute_reconciliation(rows: list[dict], branch: str, date: str, brand: str) -> dict:
    """Brand B only. Sums the typed-in Lotes (once per submission, however
    many photos it has) per transaction type and compares against ORS's actual encoded count for that
    branch/date. Shared by both the Excel report's note block and the
    live dashboard status banner, so both always show the same numbers."""
    if brand != "Brand B":
        return {"checked": False, "reachable": None, "items": [], "has_mismatch": False}

    ors_data = get_ors_lotes(branch, date, brand)
    if not ors_data:
        return {"checked": True, "reachable": False, "items": [], "has_mismatch": False}

    rms_sums: dict[str, int] = {}
    for r, lotes in zip(rows, _lotes_per_row(rows)):
        t = r.get("transaction_type", "")
        if t in RMS_TYPE_TO_ORS_FIELD:
            rms_sums[t] = rms_sums.get(t, 0) + _parse_lotes(lotes)

    items = []
    has_mismatch = False
    for rms_type, ors_field in RMS_TYPE_TO_ORS_FIELD.items():
        rms_sum = rms_sums.get(rms_type, 0)
        ors_count = ors_data.get(ors_field, 0)
        if rms_sum == 0 and ors_count == 0:
            continue  # nothing encoded on either side for this type - not worth surfacing
        match = rms_sum == ors_count
        has_mismatch = has_mismatch or not match
        items.append({"type": rms_type, "rms_sum": rms_sum, "ors_count": ors_count, "match": match})

    return {"checked": True, "reachable": True, "items": items, "has_mismatch": has_mismatch}


def _reconciliation_to_lines(result: dict) -> list[str]:
    """Formats _compute_reconciliation's structured result into the Excel
    note block's display lines."""
    if not result["checked"]:
        return []
    if not result["reachable"]:
        return ["Could not verify against ORS (unreachable or not configured)."]
    if not result["items"]:
        return ["No Brand B transaction types with ORS lotes data for this date."]
    lines = []
    for item in result["items"]:
        status = "MATCH" if item["match"] else "MISMATCH"
        lines.append(f"{item['type']}: RMS Lotes sum = {item['rms_sum']}, ORS encoded = {item['ors_count']}  [{status}]")
    return lines


def _fetch_thumbnail(url: str) -> Optional[tuple[io.BytesIO, tuple[int, int]]]:
    # openpyxl re-reads the image via its own file-like object at save time
    # (Image._data() calls img.fp.seek(0)), so we must hand it a BytesIO -
    # not a bare PIL Image, which loses .fp after convert()/thumbnail().
    if not url:
        return None
    try:
        resp = requests.get(url, timeout=IMAGE_FETCH_TIMEOUT)
        resp.raise_for_status()
        img = PILImage.open(io.BytesIO(resp.content))
        img = img.convert("RGB")
        img.thumbnail(SOURCE_SIZE)  # only ever shrinks, never upscales
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY)
        buf.seek(0)
        return buf, img.size
    except Exception:
        # A broken/slow image shouldn't fail the whole report - just skip it.
        return None


@router.get("/daily")
@limiter.limit("10/minute")
def daily_report(
    request: Request,
    branch: str = Query(...),
    date: str = Query(..., description="YYYY-MM-DD"),
    brand: str = Query("Brand A"),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("user_type") == "branch" and branch != current_user.get("branch"):
        raise HTTPException(status_code=403, detail="You can only view your own branch's report")
    if not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    rows = _fetch_upload_rows(branch, date, brand, current_user)
    rows.sort(key=lambda d: d.get("timestamp") or datetime.datetime.min)

    corporations = sorted({r.get("corporations", "") for r in rows if r.get("corporations")})
    corp_display = ", ".join(corporations) if corporations else "-"
    reconciliation_lines = _reconciliation_to_lines(_compute_reconciliation(rows, branch, date, brand))

    wb = Workbook()
    ws = wb.active
    ws.title = "Daily Report"

    def merged_header(row: int, text: str, size: int, bold: bool = True, color: Optional[str] = None):
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=IMAGE_COL)
        cell = ws.cell(row=row, column=1, value=text)
        cell.font = Font(size=size, bold=bold, color=color)
        cell.alignment = Alignment(horizontal="left", vertical="center")

    merged_header(1, "Daily Transaction Report", 16)
    merged_header(2, f"Branch: {branch}", 11)
    merged_header(3, f"Corporation: {corp_display}", 11)
    merged_header(4, f"Date: {date}", 11)
    row_cursor = 5

    if reconciliation_lines:
        merged_header(row_cursor, "Lotes Reconciliation (vs ORS) - Brand B only", 11)
        row_cursor += 1
        for line in reconciliation_lines:
            is_mismatch = "MISMATCH" in line
            merged_header(row_cursor, line, 10, bold=is_mismatch, color="CC0000" if is_mismatch else None)
            row_cursor += 1

    ws.row_dimensions[row_cursor].height = 8  # spacer row
    row_cursor += 1

    header_row = row_cursor
    for col_idx, text in enumerate(COLUMN_HEADERS, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=text)
        cell.font = Font(bold=True)

    for col_idx in range(1, IMAGE_COL):
        ws.column_dimensions[get_column_letter(col_idx)].width = 20
    ws.column_dimensions[get_column_letter(IMAGE_COL)].width = 24

    lotes_values = _lotes_per_row(rows)
    for i, data in enumerate(rows, start=header_row + 1):
        ws.cell(row=i, column=1, value=data.get("transaction_type", ""))
        ws.cell(row=i, column=2, value=data.get("uploaded_by", ""))
        ws.cell(row=i, column=3, value=lotes_values[i - header_row - 1])
        ws.row_dimensions[i].height = 115

        result = _fetch_thumbnail(data.get("image_url", ""))
        if result:
            thumb, (src_w, src_h) = result
            xl_img = XLImage(thumb)
            # Shrink only how it's DISPLAYED in the sheet; the embedded
            # source data stays at SOURCE_SIZE so zoom/resize stays sharp.
            scale = min(DISPLAY_SIZE[0] / src_w, DISPLAY_SIZE[1] / src_h, 1)
            xl_img.width = src_w * scale
            xl_img.height = src_h * scale
            xl_img.anchor = f"{get_column_letter(IMAGE_COL)}{i}"
            ws.add_image(xl_img)

    if not rows:
        ws.cell(row=header_row + 1, column=1, value="No uploads for this date.")

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    log_event(
        actor=current_user.get("sub", "unknown"),
        action="daily_report_downloaded",
        details={"branch": branch, "date": date, "rows": len(rows)},
        brand=brand,
    )

    safe_branch = branch.replace(" ", "_").replace("/", "-")
    filename = f"DailyReport_{safe_branch}_{date}_{brand.replace(' ', '')}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reconciliation-status")
@limiter.limit("30/minute")
def reconciliation_status(
    request: Request,
    branch: str = Query(...),
    date: str = Query(..., description="YYYY-MM-DD"),
    brand: str = Query("Brand A"),
    current_user: dict = Depends(get_current_user),
):
    """Lightweight live status for a dashboard banner - same comparison as
    the daily report's reconciliation block, but skips image fetching
    entirely so it's fast enough to check on page load / after an upload,
    not just when downloading the full Excel."""
    if current_user.get("user_type") == "branch" and branch != current_user.get("branch"):
        raise HTTPException(status_code=403, detail="You can only check your own branch's status")
    if not admin_brand_allowed(current_user, brand):
        raise HTTPException(status_code=403, detail="This brand is outside your assigned scope")

    rows = _fetch_upload_rows(branch, date, brand, current_user)
    return _compute_reconciliation(rows, branch, date, brand)
