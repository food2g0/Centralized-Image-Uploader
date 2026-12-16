"""
Read-only integration with ORS (Operation Report System) - the sister
system where branches encode the actual transaction numbers as text; RMS
only holds the photographic evidence. This lets RMS's Brand B daily report
cross-check its uploaded "Lotes" figures against what was actually encoded
in ORS for the same branch/date.

Brand B only (2026-10-28, explicit user decision - Brand B's limited
transaction set makes this tractable; Brand A not wired up). Only 5 of
RMS's 8 Brand B transaction types have an ORS equivalent to check against
- Jewelry Redeem and Money Changer Buy/Sell have no lotes tracking in ORS
at all (confirmed directly in ORS's own source), so they're intentionally
absent from RMS_TYPE_TO_ORS_FIELD below rather than guessed.
"""
import logging
import os
from typing import Optional

import requests

log = logging.getLogger("ors_client")

ORS_API_URL = os.environ.get("ORS_API_URL", "https://api.operation-report-system.online")
ORS_RMS_SYNC_SECRET = os.environ.get("ORS_RMS_SYNC_SECRET", "")
ORS_REQUEST_TIMEOUT = 6

# RMS transaction_type name -> ORS response field name (see ORS's own
# /api/v2/external/rms-lotes docstring for the full mapping rationale,
# including the inferred "Palawan Pay In" -> palawan_sc_lotes mapping).
RMS_TYPE_TO_ORS_FIELD = {
    "Palawan Sendout": "palawan_sendout_lotes",
    "Palawan Payout": "palawan_payout_lotes",
    "Palawan Pay In": "palawan_payin_lotes",
    "Jewelry New": "jewelry_new_lotes",
    "Jewelry Renew": "jewelry_renew_lotes",
}


def get_ors_lotes(branch: str, date: str, brand: str) -> Optional[dict]:
    """Fetch that branch/date's lotes figures from ORS. Returns None (not
    an exception) on any failure - a reconciliation note is a nice-to-have
    on the report, never something that should break report generation if
    ORS is slow, down, or not configured."""
    if not ORS_RMS_SYNC_SECRET:
        log.warning("ORS_RMS_SYNC_SECRET not set - skipping lotes check")
        return None
    ors_brand = "brand_b" if brand == "Brand B" else "brand_a"
    try:
        resp = requests.get(
            f"{ORS_API_URL}/api/v2/external/rms-lotes",
            params={"brand": ors_brand, "branch": branch, "date": date},
            headers={
                "X-RMS-Sync-Secret": ORS_RMS_SYNC_SECRET,
                "User-Agent": "Mozilla/5.0 (compatible; RMS-ORS-Integration/1.0)",
            },
            timeout=ORS_REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            log.warning(
                "ORS lotes check failed: HTTP %s for branch=%r date=%r brand=%r - body: %s",
                resp.status_code, branch, date, ors_brand, resp.text[:500],
            )
            return None
        return resp.json()
    except Exception as e:
        log.warning(
            "ORS lotes check raised %s: %s (branch=%r date=%r brand=%r)",
            type(e).__name__, e, branch, date, ors_brand,
        )
        return None
