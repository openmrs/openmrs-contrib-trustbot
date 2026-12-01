# Proposal

## Why

A security review of this service, independently verified against the
actual code, found that a Discourse Workflow request's HMAC signature
covers only the raw request body — never the `X-Discourse-Workflow`
header that selects which `rules.yaml` rule fires. Since every Workflow
payload uses the same minimal shape (a top-level `username`, plus
whatever the rule's action needs), anyone who has seen one valid signed
request — including via a DEBUG log, which logs the signature header in
full today — can resend that exact body under a *different* workflow
name and it still passes verification, since the signature doesn't
depend on the header. Concretely: a captured `untrusted` (revoke)
request's signed body can be replayed as `trusted` (grant) for whatever
username it carried. There is also no replay-window check at all today
(removed in `restructure-discourse-triggers` under the rationale that
every action is idempotent, so a replay is harmless) — but that
rationale predates revoke rules existing alongside grant rules: an old
captured `trusted` body can now be replayed indefinitely to silently
undo a legitimate later revoke.

This is Batch A of a broader security remediation plan; this proposal's
scope is limited to this header-forgery/replay issue and two closely
related findings in the same area (a dormant `user_promoted` trap, and
the DEBUG log leak that makes the exploit trivial).

## What Changes

- The Discourse Workflow payload (fully authored by the OpenMRS team's
  own Code step, unlike native webhooks) SHALL be required to carry its
  own `workflow` and `timestamp` fields, both covered by the
  existing signature since they're part of the signed body. **BREAKING**:
  existing Discourse Workflow Code steps must be updated to add these
  two fields to the payload before computing the signature — README.md's
  setup instructions are updated accordingly.
  - `workflow` SHALL be cross-checked against the `X-Discourse-Workflow`
    header; a mismatch is rejected with HTTP 400. This closes the
    header-swap replay (a captured body can no longer be relabeled).
  - `timestamp` (ISO 8601) SHALL be within a configurable replay window
    (`discourse.replay_window_seconds` in `config.yaml`, default 300);
    outside it, HTTP 400. This closes indefinite replay.
- Native Discourse webhooks (`X-Discourse-Event`) are **not** changed by
  this proposal: Discourse computes that payload and signature entirely
  on its own servers, so we cannot add a project-controlled field to
  what's signed. This residual exposure is documented as an accepted,
  Discourse-side limitation (see design.md), distinct from the Workflow
  fix above.
- `src/triggers/discourse_webhook.py`'s `_parse_user_promoted()` now
  rejects (HTTP 400, same pattern as a missing username) a payload whose
  `trust_level` is below a configured minimum, so the currently
  commented-out `user_promoted` example rule in
  `config/rules.example.yaml` can't silently grant on every promotion
  (TL0→TL1 included) if someone uncomments it without realizing this gap
  existed.
- `src/logging_setup.py`'s `REDACTED_HEADER_NAMES` gains
  `x-discourse-workflow-signature` and `x-discourse-event-signature`, so
  DEBUG logging never leaks a usable signature again, for either trigger
  path.

## Capabilities

### Modified Capabilities
- `discourse-workflow-trigger`: signature verification's scope, the
  payload contract, and a new replay-window requirement all change.
- `discourse-webhook-trigger`: `user_promoted`'s trust-level handling
  gains an enforced minimum.
- `debug-logging`: the credentials-never-logged requirement's redacted
  header set grows by two.

## Impact

- `src/api/webhooks.py`: the Workflow branch gains `workflow`/
  `timestamp` validation after signature verification; the native
  webhook branch is unchanged.
- `src/triggers/discourse_webhook.py`: `_parse_user_promoted()` gains a
  trust-level check.
- `src/config.py`: `DiscourseConfig` gains `replay_window_seconds: int = 300`.
- `src/logging_setup.py`: `REDACTED_HEADER_NAMES` grows by two entries.
- `README.md`: the Discourse Workflow setup section's Code-step/payload
  instructions are updated to include `workflow` and `timestamp`.
- `config/rules.example.yaml`, `openspec/specs/config-schema.md`: the
  Workflow payload example and the commented-out `user_promoted` example
  are updated to match.
- Existing tests in `tests/unit/api/test_webhooks.py`,
  `tests/integration/test_discourse_workflow_flow.py`,
  `tests/unit/triggers/test_discourse_workflow.py`, and
  `tests/unit/triggers/test_discourse_webhook.py` need their Workflow
  payload fixtures updated to include the two new required fields; new
  tests cover the rejection paths.
- No changes to the native webhook path's code, tests, or spec beyond
  the `user_promoted` trust-level check.
