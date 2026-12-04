"""Shared source-IP derivation for per-source-IP rate limiting.

Used by both the Discourse webhook route (src/api/webhooks.py) and the
admin log-level route (src/api/admin.py) -- see
harden-infra-and-admin-exposure's design.md for why this was extracted
rather than duplicated.
"""

from __future__ import annotations

from fastapi import Request


def source_ip(request: Request) -> str:
    """Source IP for rate-limiting: last X-Forwarded-For address, else the connecting client.

    The LAST hop, not the first: per README.md's documented single
    reverse-proxy deployment, nginx's `$proxy_add_x_forwarded_for`
    appends the real connecting peer's address to whatever value a
    caller already sent -- so the first value is attacker-suppliable,
    while the last is the one the trusted proxy itself added.
    """
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"
