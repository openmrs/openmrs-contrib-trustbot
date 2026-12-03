# Proposal

## Why

A security review, independently verified, found that `/trust-status`'s
target OpenMRS ID reaches `src/integrations/discourse.py`'s
`get_trust_level()` — which calls pydiscourse's `DiscourseClient.user()`,
building the request path via plain f-string concatenation
(`f"/users/{username}.json"`) and then string-concatenating that onto
the Discourse base URL with no escaping — completely unvalidated.
Confirmed by direct experiment that Python's `requests` library
normalizes `..` dot-segments in a URL path *before* sending
(`requests.Request('GET', 'https://talk.openmrs.org/users/../admin/users/list/active.json').prepare().url`
resolves to `'https://talk.openmrs.org/admin/users/list/active.json'`).
So `/trust-status ../admin/users/list/active`, issued from the trusted
Slack channel, makes the bot send an authenticated request to an
arbitrary Discourse API path using the service's own Discourse API
key — a path-traversal/SSRF, impact bounded by that key's scope. This
is the one finding from the review confirmed as a live, directly
exploitable vulnerability, not just a hardening gap, and is this
change's primary motivation.

The same unvalidated value also causes two smaller, related problems:
a Discourse Workflow payload with `"username": ""` passes the only
check that exists today (field presence, not non-emptiness); and raw
Slack markup in a target ID (e.g. `<@everyone>`) gets echoed verbatim
into the trusted channel and into `/trust-activity`'s feed.

## What Changes

- A new shared validator, `normalize_openmrs_id()`, checked at every
  point an OpenMRS ID enters the system: `/trust`, `/trust-revoke`,
  `/trust-status` (Slack), and the `user_promoted`/badge-event/Workflow
  Discourse triggers. Valid: 1–64 characters, limited to
  `[A-Za-z0-9._-]`, after stripping surrounding whitespace. Everything
  else (blank, too long, or containing any other character — including
  `/`, which enabled the path traversal above, and `<`, `>`, `@`, `|`,
  backtick, which enable Slack markup injection) is rejected.
- The same validator also lowercases the result. Keycloak's own
  username lookup is already effectively case-insensitive (confirmed:
  the installed `python-keycloak` library's `get_user_id()` lowercases
  the input before an exact-match query), so this doesn't change which
  Keycloak account resolves — it only makes this service's own audit
  log and messages consistent, fixing the fragmentation between e.g.
  `/trust ALICE` and a later `/trust-status alice` showing up as
  unrelated entries.
- Each call site keeps its own existing error-handling convention
  rather than gaining a new one: the three Slack commands collapse an
  invalid ID into the same "Usage: ..." hint already shown for a blank
  one (matching `/trust-activity`'s existing precedent of not
  distinguishing "blank" from "invalid" with separate messages); the
  two Discourse trigger builders reject with the same loud `ValueError`
  (HTTP 400) already used for a missing `username` field.
- `/trust-status`'s immediate-acknowledgment visibility check (added by
  the already-archived `add-slack-command-echo-visibility` change)
  currently treats any non-blank argument as "the result will be
  visible." **BREAKING for that check's edge case**: an argument that's
  non-blank but invalid must now also be treated as making the ack
  ephemeral, or the immediate ack and the eventual ephemeral usage hint
  would disagree on visibility again, which that earlier change was
  built to prevent.

## Capabilities

### New Capabilities
- `openmrs-id-validation`: the format an OpenMRS ID must satisfy to be
  accepted at any entry point into the rules engine or a read-only
  lookup, and what happens when it isn't — a shared, cross-cutting
  capability the per-command/trigger specs below reference, mirroring
  how `slack-response-visibility` was introduced as a shared capability
  rather than duplicated per command.

### Modified Capabilities
- `slack-trust-command`, `slack-revoke-command`: "A valid command
  triggers rule evaluation" gains a rejection scenario for an
  OpenMRS ID that fails the new capability's format check.
- `slack-trust-status-command`: "The response reports current access
  and recent history" now cross-references the new capability; this is
  also where the SSRF lived, since this command is the one that reaches
  Discourse directly with the raw argument.
- `slack-response-visibility`: the existing "usage hint" and
  "immediate acknowledgment" requirements' scenarios, which today only
  cover a *blank* OpenMRS ID for `/trust`/`/trust-revoke`/`/trust-status`,
  are extended to also cover one that fails the new format check —
  this is the actual home of "what the user sees" for that case, not
  the per-command specs above.
- `discourse-workflow-trigger`: "The payload's top-level `username`
  identifies the target" gains a rejection scenario for an
  invalid-but-present value.
- `discourse-webhook-trigger`: "user_promoted resolves the target from
  the serialized user" and "Badge events require a username in the
  payload" both gain the same.

## Impact

- New file: `src/validation.py` (`normalize_openmrs_id()`).
- `src/triggers/slack.py`: `build_trust_event()`/`build_revoke_event()`
  use the validator; invalid input becomes `openmrs_id=""`, routing
  through the existing blank-argument path unchanged.
- `src/integrations/slack.py`: `_handle_trust_status()` uses the
  validator the same way; `create_slack_app()`'s `/trust-status`
  ack-time `argument_ok` check is updated to use it too (the two other
  commands' ack-time checks already re-derive from
  `build_trust_event()`/`build_revoke_event()`, so they need no change).
- `src/triggers/discourse_workflow.py`, `src/triggers/discourse_webhook.py`:
  `build_event()` in each validates the resolved `openmrs_id` once,
  centrally, right before constructing the `TriggerEvent` — rather than
  duplicating the check inside every individual payload parser.
- No change to `src/engine/models.py` (`TriggerEvent.openmrs_id`
  remains an unvalidated `str` field — the validation boundary is at
  the trigger-building layer, consistent with this project's existing
  pattern of validating at construction, not via a model-level
  validator).
- Existing tests whose username fixtures are uppercase or outside the
  new allow-list need updating; surveyed and enumerated in tasks.md.
