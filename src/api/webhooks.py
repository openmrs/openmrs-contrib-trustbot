"""POST /webhook/discourse — native Discourse webhooks and Discourse Workflows.

Per specs/discourse-webhook-trigger/spec.md and
specs/discourse-workflow-trigger/spec.md, this single endpoint handles two
distinct delivery mechanisms, branching on which header is present:

  Native Discourse webhook (X-Discourse-Event present):
    1. Verifies X-Discourse-Event-Signature (HMAC-SHA256 over the raw
       body, using DISCOURSE_WEBHOOK_SECRET); rejects with HTTP 403.
    2. Parses the JSON body.
    3. Looks up a parser for the X-Discourse-Event value (NOT
       X-Discourse-Event-Type, which is only the coarse delivery
       category — e.g. both user_badge_granted and user_badge_revoked
       share X-Discourse-Event-Type: user_badge; only X-Discourse-Event
       actually distinguishes them, confirmed via live capture). If no
       parser is registered for the name, acknowledges with HTTP 200
       and takes no action (not an error — see
       src/triggers/discourse_webhook.py). If a registered parser
       cannot resolve a target OpenMRS ID from the payload, rejects
       with HTTP 400 (a real error, not a silent no-op).
    4. Builds a `webhook` TriggerEvent and evaluates it against the
       rules engine.

  Discourse Workflow (X-Discourse-Workflow present, and no
  X-Discourse-Event):
    1. Verifies X-Discourse-Workflow-Signature (HMAC-SHA256 over the raw
       body, using DISCOURSE_WORKFLOW_SECRET); rejects with HTTP 403.
    2. Parses the JSON body; requires a top-level `username` field.
    3. Requires the payload's top-level `workflow` field to match the
       X-Discourse-Workflow header value, and a top-level `timestamp`
       (ISO 8601) within `discourse.replay_window_seconds` of now;
       rejects with HTTP 400 otherwise (see _validate_workflow_envelope
       and secure-discourse-trigger-signing design.md for why -- the
       header alone isn't covered by the signature, so without this a
       captured signed body could be replayed under a different
       workflow name, or indefinitely).
    4. Builds a `workflow` TriggerEvent (named after the header's
       value — any name, not a single hardcoded one) and evaluates it
       against the rules engine.

  Neither header present: HTTP 400.

Both branches respond HTTP 200 once processed, regardless of whether any
rule matched. The Workflow branch's replay-window check (see above) was
removed in restructure-discourse-triggers under the rationale that every
action is idempotent, so a replay is harmless -- re-added in
secure-discourse-trigger-signing once that stopped holding (a stale
`trusted` replay can undo a legitimate later revoke). The native webhook
branch still has no replay-window check: Discourse controls that payload
and signature entirely, so this project can't add a signed field to it
the way the Workflow path's payload (fully authored by this project) can
-- an accepted, documented limitation, not an oversight. There's no
framework here doing signature verification or request-context plumbing
for us the way slack-bolt does for the Slack commands — this module
hand-rolls both.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request

from src.engine import evaluator
from src.engine.loader import load_rules
from src.logging_setup import redact_headers
from src.ratelimit import RateLimiter
from src.triggers import discourse_webhook, discourse_workflow

logger = logging.getLogger(__name__)


@dataclass
class WebhookContext:
    """Per-router-instance context the webhook handler needs beyond the raw request."""

    webhook_secret: str
    workflow_secret: str
    discourse_base_url: str
    audit_conn: sqlite3.Connection
    rate_limiter: RateLimiter
    dry_run: bool = False
    replay_window_seconds: int = 300
    minimum_promotion_trust_level: int = 2


def _verify_signature(raw_body: bytes, signature_header: str | None, secret: str) -> bool:
    """Constant-time verification of a `sha256=<hex>` HMAC signature header."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    provided_digest = signature_header.removeprefix("sha256=")
    expected_digest = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided_digest, expected_digest)


def _parse_json_object(raw_body: bytes) -> dict:
    """Parse the request body as a JSON object. Raises ValueError on any problem."""
    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError("payload must be a JSON object")

    return payload


def _validate_workflow_envelope(
    payload: dict, *, header_workflow_name: str, replay_window_seconds: int
) -> None:
    """Raise ValueError if the signed payload's workflow/timestamp binding fails.

    `workflow` and `timestamp` are both part of the signed body, so
    neither can be tampered with here without invalidating the
    signature already checked by the caller -- these checks instead
    guard against a different, still-validly-signed captured request
    being replayed under a different X-Discourse-Workflow header value
    (workflow/header mismatch), or replayed long after it was first
    sent (timestamp outside the replay window). Presence/format checks
    for both fields run before either the mismatch check or the
    window check, so a payload missing one field always reports that,
    regardless of the other field's state.
    """
    payload_workflow_name = payload.get("workflow")
    if not isinstance(payload_workflow_name, str) or not payload_workflow_name:
        raise ValueError("payload missing required 'workflow' field")

    timestamp = payload.get("timestamp")
    if not isinstance(timestamp, str):
        raise ValueError("payload missing required 'timestamp' field")
    try:
        event_time = datetime.fromisoformat(timestamp)
    except ValueError as exc:
        raise ValueError(f"'timestamp' is not a valid ISO 8601 string: {exc}") from exc

    if payload_workflow_name != header_workflow_name:
        raise ValueError(
            f"payload 'workflow' field ({payload_workflow_name!r}) does not match "
            f"X-Discourse-Workflow header ({header_workflow_name!r})"
        )

    if event_time.tzinfo is None:
        event_time = event_time.replace(tzinfo=UTC)
    delta_seconds = abs((datetime.now(UTC) - event_time).total_seconds())
    if delta_seconds > replay_window_seconds:
        raise ValueError("timestamp outside replay window")


def _source_ip(request: Request) -> str:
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


def create_webhooks_router(
    *,
    webhook_secret: str,
    workflow_secret: str,
    discourse_base_url: str,
    audit_conn: sqlite3.Connection,
    rate_limiter: RateLimiter,
    dry_run: bool = False,
    replay_window_seconds: int = 300,
    minimum_promotion_trust_level: int = 2,
) -> APIRouter:
    """Construct and return the configured webhook router."""
    context = WebhookContext(
        webhook_secret=webhook_secret,
        workflow_secret=workflow_secret,
        discourse_base_url=discourse_base_url,
        audit_conn=audit_conn,
        rate_limiter=rate_limiter,
        dry_run=dry_run,
        replay_window_seconds=replay_window_seconds,
        minimum_promotion_trust_level=minimum_promotion_trust_level,
    )
    router = APIRouter()

    def _evaluate_and_execute(event) -> None:
        rule_set = load_rules()
        matched_rules = evaluator.evaluate(rule_set, event)
        for rule in matched_rules:
            evaluator.execute_rule(rule, event, conn=context.audit_conn, dry_run=context.dry_run)

    @router.post("/webhook/discourse")
    async def discourse_webhook_route(request: Request) -> dict:
        logger.debug("received request: headers=%s", redact_headers(dict(request.headers)))

        source_ip = _source_ip(request)
        if not context.rate_limiter.is_allowed(source_ip):
            logger.warning("Discourse webhook rate limit exceeded for source IP %s", source_ip)
            raise HTTPException(status_code=429, detail="rate limit exceeded")

        raw_body = await request.body()
        event_name = request.headers.get("X-Discourse-Event")
        workflow_name = request.headers.get("X-Discourse-Workflow")

        if event_name is not None:
            if not _verify_signature(
                raw_body, request.headers.get("X-Discourse-Event-Signature"), context.webhook_secret
            ):
                logger.warning("Discourse webhook rejected: invalid signature from %s", source_ip)
                raise HTTPException(status_code=403, detail="invalid signature")

            try:
                payload = _parse_json_object(raw_body)
                event = discourse_webhook.build_event(
                    event_name,
                    payload,
                    discourse_base_url=context.discourse_base_url,
                    minimum_promotion_trust_level=context.minimum_promotion_trust_level,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

            if event is None:
                return {"status": "ok"}

            _evaluate_and_execute(event)
            return {"status": "ok"}

        if workflow_name is not None:
            if not _verify_signature(
                raw_body, request.headers.get("X-Discourse-Workflow-Signature"), context.workflow_secret
            ):
                logger.warning("Discourse workflow rejected: invalid signature from %s", source_ip)
                raise HTTPException(status_code=403, detail="invalid signature")

            try:
                payload = _parse_json_object(raw_body)
                _validate_workflow_envelope(
                    payload,
                    header_workflow_name=workflow_name,
                    replay_window_seconds=context.replay_window_seconds,
                )
                event = discourse_workflow.build_event(
                    workflow_name, payload, discourse_base_url=context.discourse_base_url
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

            _evaluate_and_execute(event)
            return {"status": "ok"}

        raise HTTPException(status_code=400, detail="unrecognized request: no event-type or workflow header")

    return router
