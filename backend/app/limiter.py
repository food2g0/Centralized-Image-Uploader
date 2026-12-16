"""
Shared rate limiter instance - lives in its own module so route files can
import it without a circular dependency on main.py (which wires it into
the app and needs to import the route modules).

Keyed on the real client IP, NOT slowapi's default get_remote_address().
That default reads request.client.host - the raw TCP socket peer - which on
Cloud Run is NOT the original internet client. Cloud Run terminates TLS and
proxies every request to the container itself (confirmed via Cloud Run's
own container-contract docs: "requests are proxied... to the container"),
so request.client.host reflects Cloud Run's own infrastructure, the same
for every request regardless of who's actually calling. A limiter keyed on
that isn't "per attacker IP" at all - it's one shared bucket every caller
(real users and every bot) draws from together, so one aggressive bot can
exhaust the quota for everyone else, and the limiter does nothing to tell
different bots apart.
"""
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address


def get_client_ip(request: Request) -> str:
    """The real client IP for THIS deployment specifically: Cloud Run is the
    only hop between the internet and this container (no customer-managed
    load balancer in front, per this project's setup) - it appends the
    actual connecting peer as the LAST entry of X-Forwarded-For on every
    request it forwards. Taking the last entry (not the conventional first)
    is what makes this safe against a client stuffing fake entries at the
    FRONT of the header to spoof a different IP per request and dodge the
    limiter - nothing after their own real hop is attacker-controlled,
    since Cloud Run's own proxy is the one that appends it.
    Falls back to the raw socket address when the header is absent
    entirely (local dev with no proxy in front)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        # The last NON-EMPTY entry, not just the last split segment - a
        # malformed/trailing-comma header (e.g. "1.2.3.4, ") would otherwise
        # fall through to the broken get_remote_address() fallback below.
        for entry in reversed(forwarded.split(",")):
            candidate = entry.strip()
            if candidate:
                return candidate
    return get_remote_address(request)


limiter = Limiter(key_func=get_client_ip, default_limits=["200/minute"])
