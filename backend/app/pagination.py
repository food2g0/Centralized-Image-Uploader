"""
Cursor-based Firestore pagination - replaces the old "read up to N docs,
order by timestamp, slice in Python" pattern that used to live in
uploads.py/head_office.py/audit.py. That pattern had two real costs: every
single page view re-read the WHOLE capped window regardless of how many
rows were actually displayed (page 1 and page 10 both cost the full cap),
and once a collection grew past the cap, older history became silently,
permanently unreachable - "Next" just kept re-slicing the same capped
window forever.

This fetches only what's needed per page, continuing in batches past
Python-only filters (e.g. filename substring search, which Firestore can't
do natively) that a single batch might not satisfy. There's no cutoff -
only a safety ceiling on how much one single request will scan
(MAX_DOCS_SCANNED_PER_REQUEST); hitting it just means the next "Next"
click picks up scanning where this one left off, instead of the result
silently missing data forever.
"""
import datetime
from typing import Callable, Optional

MAX_DOCS_SCANNED_PER_REQUEST = 3000
BATCH_SIZE = 200


def encode_cursor(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    return str(value)


def decode_cursor(cursor: Optional[str]) -> Optional[datetime.datetime]:
    if not cursor:
        return None
    try:
        return datetime.datetime.fromisoformat(cursor)
    except ValueError:
        return None


def paginate(
    base_query,
    cursor: Optional[str],
    page_size: int,
    post_filter: Callable[[dict], bool],
    order_field: str = "timestamp",
):
    """base_query: a Firestore Query with .where() clauses already applied,
    but NOT yet order_by/limit/start_after. post_filter: predicate run on
    each doc's dict (with doc_id already set) for filters that can't be
    pushed to Firestore - return True to keep. Returns (items, next_cursor):
    next_cursor is None when there's genuinely nothing more to page to."""
    after = decode_cursor(cursor)
    items: list[dict] = []
    last_seen_value = after
    scanned = 0
    exhausted = False

    while len(items) < page_size and scanned < MAX_DOCS_SCANNED_PER_REQUEST:
        q = base_query.order_by(order_field, direction="DESCENDING").limit(BATCH_SIZE)
        if last_seen_value is not None:
            q = q.start_after({order_field: last_seen_value})
        batch = list(q.stream())
        if not batch:
            exhausted = True
            break

        scanned += len(batch)
        broke_early = False
        for doc in batch:
            data = doc.to_dict() or {}
            data["doc_id"] = doc.id
            last_seen_value = data.get(order_field)
            if post_filter(data):
                items.append(data)
                if len(items) >= page_size:
                    broke_early = True
                    break

        # Only genuinely exhausted if we looked at the WHOLE batch without
        # filling the page AND Firestore gave us fewer than we asked for -
        # breaking early mid-batch (found enough before finishing it) does
        # NOT mean there's nothing left, even if the fetched batch itself
        # was small (e.g. a 69-doc collection fits in one batch of 200, but
        # a 5-item page breaks after doc 5 - the other 64 are still there).
        if not broke_early and len(batch) < BATCH_SIZE:
            exhausted = True
            break

    has_more = not exhausted
    next_cursor = encode_cursor(last_seen_value) if has_more else None
    return items, next_cursor
