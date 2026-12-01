# Tasks

## 1. Config fields

- [x] 1.1 Add `replay_window_seconds: int = 300` to `DiscourseConfig`
      (`src/config.py`) and `minimum_promotion_trust_level: int = 2`
      alongside it. Verify with a unit test that `ServiceConfig` parses
      correctly both with and without these fields present in the YAML
      (defaults apply when omitted).

## 2. Workflow signature: bind workflow and timestamp

- [x] 2.1 In `src/api/webhooks.py`'s Workflow branch, after signature
      verification and JSON parsing, require a top-level `workflow`
      field equal to the `X-Discourse-Workflow` header value — reject
      with HTTP 400 (missing field, or mismatch) before building the
      `TriggerEvent`. Verify with unit tests in
      `tests/unit/api/test_webhooks.py` covering: missing `workflow`,
      and `workflow` present but not matching the header.
- [x] 2.2 Require a top-level `timestamp` field (ISO 8601 string);
      reject with HTTP 400 if missing or unparseable. Reject with HTTP
      400 if it falls outside `context.replay_window_seconds` (sourced
      from `config.discourse.replay_window_seconds`, threaded into
      `create_webhooks_router()` the same way `webhook_secret` etc.
      already are) of the current time, past or future. Verify with
      unit tests covering: missing `timestamp`, malformed `timestamp`,
      a `timestamp` just inside the window (accepted), and one just
      outside it in both directions (rejected).
- [x] 2.3 Update `tests/integration/test_discourse_workflow_flow.py`'s
      `post_workflow_event()` fixture to include `workflow` and a
      fresh `timestamp` in every payload it builds, so the existing
      successful-grant/no-op/dry-run tests keep passing against the new
      requirement. Verify by running that file and confirming all
      existing tests still pass unmodified otherwise.
- [x] 2.4 Update `tests/unit/triggers/test_discourse_workflow.py` if it
      constructs payloads directly (rather than through the HTTP route)
      to confirm `build_event()` itself is unaffected by these two new
      fields (they're validated in `src/api/webhooks.py`, before
      `build_event()` is ever called, so `build_event()` itself needs no
      code change — this task is verification only, confirming that
      assumption holds).

## 3. user_promoted trust-level guard

- [x] 3.1 In `src/triggers/discourse_webhook.py`, widen
      `PAYLOAD_PARSERS`' value type to
      `Callable[[dict], tuple[str, dict] | None]` and change
      `_parse_user_promoted()` to return `None` (instead of resolving)
      when `trust_level` is below a `minimum_trust_level` parameter
      threaded in from `build_event()`'s caller (ultimately
      `config.discourse.minimum_promotion_trust_level`). Update
      `build_event()` to treat a parser returning `None` the same as an
      unregistered event name (return `None`, caller acks HTTP 200, no
      action). Verify with unit tests in
      `tests/unit/triggers/test_discourse_webhook.py` covering:
      `trust_level` at the minimum (resolves), one below it (returns
      `None`), and confirm `src/api/webhooks.py`'s caller already acks
      200 for a `None` `build_event()` result (it does today, for
      unregistered event names — add an integration test in
      `tests/integration/test_discourse_webhook_flow.py` confirming a
      sub-threshold `user_promoted` webhook gets HTTP 200 with no audit
      row written).

## 4. DEBUG log redaction

- [x] 4.1 Add `"x-discourse-workflow-signature"` and
      `"x-discourse-event-signature"` to `REDACTED_HEADER_NAMES`
      (`src/logging_setup.py`). Verify with a unit test in
      `tests/unit/test_logging_setup.py` (or wherever
      `redact_headers()` is currently tested) asserting both header
      names are redacted case-insensitively, mirroring the existing
      `Authorization` test.

## 5. Documentation

- [x] 5.1 Update README.md's "Set up a Discourse Workflow" section: the
      Code step must now add `workflow` (matching its own
      `X-Discourse-Workflow` header value) and `timestamp` (current
      time, ISO 8601) to the payload object before computing the
      signature. Verify by reading the updated section end-to-end for
      consistency with the actual new requirement.
- [x] 5.2 Update `config/rules.example.yaml`'s commented-out
      `user_promoted` example rule's comment to document the enforced
      `discourse.minimum_promotion_trust_level` default (2) and that a
      below-threshold promotion is silently ignored, not an error.
      Update `openspec/specs/config-schema.md`'s `discourse:` section
      and Workflow payload example to match both this change and 5.1.
      Verify by cross-checking the doc's payload example against what
      `src/api/webhooks.py` now actually requires.

## 6. Full-suite verification

- [x] 6.1 Run the full test suite (`pytest`) and confirm it passes,
      including every test updated or added above and the rest of the
      suite (native webhook path, Slack commands, etc.) unaffected by
      this change.

## Workflow follow-up

- [x] Update the live Discourse Workflow's Code step to add `workflow`
  to both workflow payloads (`timestamp` was already present). Done by
  the user ahead of the code deploy.
- Confirm live, against the real Discourse instance, that a genuine
  Workflow-triggered grant/revoke still succeeds end-to-end after both
  the Code step and the code are updated.
- Confirm live that a deliberately stale or mismatched test request is
  rejected with HTTP 400, not silently accepted.
- Archive this change once implementation and live verification are
  complete, then continue to Batch B (input validation at the
  grant/revoke entry points) per the approved plan at
  /Users/bmamlin/.claude/plans/squishy-soaring-thimble.md.
