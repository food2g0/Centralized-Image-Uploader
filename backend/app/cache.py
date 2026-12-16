"""
Tiny in-process TTL cache for small, slow-changing Firestore collections
(Branches_Index, Transaction_Types) that get read in FULL on nearly every
page load across the whole app (branch dropdowns, transaction-type
filters) - confirmed via BigQuery billing export as the single largest
Firestore cost line item once real traffic started hitting the web app.
Neither collection changes more than a few times a day in practice (an
admin occasionally adds/renames a branch or type), so serving a short-lived
cached copy to every caller instead of re-reading the whole collection on
every single request cuts read ops by roughly (requests per TTL window)x,
at the cost of up to TTL_SECONDS of staleness after an edit.

Per Cloud Run container instance, not global - under autoscaling each
instance keeps its own copy, which still cuts reads by orders of magnitude
versus one full read per request.
"""
import time
from typing import Callable, Generic, TypeVar

T = TypeVar("T")


class TTLCache(Generic[T]):
    def __init__(self, ttl_seconds: float):
        self.ttl_seconds = ttl_seconds
        self._value: T | None = None
        self._expires_at = 0.0

    def get_or_set(self, compute: Callable[[], T]) -> T:
        now = time.monotonic()
        if self._value is None or now >= self._expires_at:
            self._value = compute()
            self._expires_at = now + self.ttl_seconds
        return self._value

    def invalidate(self) -> None:
        self._expires_at = 0.0
