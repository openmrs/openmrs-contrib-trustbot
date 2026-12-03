"""Shared OpenMRS ID validation, used at every point one enters the system.

See openspec/changes/archive/*-validate-openmrs-id/design.md for why this
exists: an unvalidated OpenMRS ID reaching src/integrations/discourse.py's
get_trust_level() (via /trust-status) enabled a path-traversal/SSRF --
pydiscourse builds the request path via plain string concatenation, and
`requests` normalizes `..` dot-segments before sending. Applying the same
check at every entry point (not just the one with a confirmed exploit)
also closes two related gaps: a blank Discourse Workflow `username` field
(present but empty, passing a field-presence check alone) and raw Slack
markup in a target ID getting echoed into a channel message.
"""

from __future__ import annotations

import re

_OPENMRS_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def normalize_openmrs_id(raw: str) -> str | None:
    """Return a normalized (lowercased) OpenMRS ID, or None if `raw` isn't a valid one.

    Valid: 1-64 characters after stripping whitespace, limited to ASCII
    letters, digits, '.', '_', and '-'. Lowercasing matches Keycloak's
    own username lookup, which is already case-insensitive (python-keycloak's
    KeycloakAdmin.get_user_id() lowercases client-side before an exact-match
    query) -- this doesn't change which Keycloak account resolves, it only
    makes this service's own audit log and messages consistent.
    """
    candidate = raw.strip()
    if not _OPENMRS_ID_PATTERN.match(candidate):
        return None
    return candidate.lower()
