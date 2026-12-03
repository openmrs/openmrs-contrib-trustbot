# Tasks

## 1. Shared validator

- [x] 1.1 Create `src/validation.py` with `normalize_openmrs_id(raw: str) ->
      str | None`: strip whitespace, match `^[A-Za-z0-9._-]{1,64}$`,
      return the lowercased match or `None`. Verify with unit tests
      covering: a valid lowercase ID, a valid mixed-case ID (returns
      lowercased), blank/whitespace-only (returns `None`), a `/`
      character anywhere in the string (returns `None`, the exact
      SSRF-enabling case), Slack markup characters `<>@|` and a
      backtick (each returns `None`), a 65-character string (returns
      `None`), and a 64-character string (returns the value).

## 2. `/trust` and `/trust-revoke`

- [x] 2.1 In `src/triggers/slack.py`, change `build_trust_event()` and
      `build_revoke_event()` to compute `openmrs_id = normalize_openmrs_id(
      command.get("text") or "") or ""` instead of the current
      `.strip()`. Verify with unit tests in `tests/unit/triggers/test_slack.py`
      covering: a valid ID (passes through, lowercased), an invalid ID
      (e.g. containing `/`) resolves to `openmrs_id=""`, and a blank
      argument still resolves to `openmrs_id=""` as before (regression
      check — don't just add new tests, confirm the existing blank-argument
      test still passes unchanged).
- [x] 2.2 Verify (no code change expected, confirm the assumption from
      design.md holds) that `/trust`'s and `/trust-revoke`'s
      ack-time visibility checks in `create_slack_app()`
      (`src/integrations/slack.py`) — which call `build_trust_event()`/
      `build_revoke_event()` a second time and check `event.openmrs_id`
      truthiness — correctly produce a bare (non-in-channel) `ack()` for
      an invalid-but-non-blank argument, now that task 2.1 makes those
      builders blank out `openmrs_id` on invalid input. Add a test in
      `tests/integration/test_slack_echo_visibility.py` for this exact
      case (invalid-format argument, not just blank) for both commands.

## 3. `/trust-status`

- [x] 3.1 In `src/integrations/slack.py`'s `_handle_trust_status()`, change
      `openmrs_id = (command.get("text") or "").strip()` to
      `openmrs_id = normalize_openmrs_id(command.get("text") or "") or ""`.
      Verify with unit/integration tests covering: a valid ID (unaffected),
      an invalid ID (e.g. `../admin/users/list/active`) produces the
      same "Usage: `/trust-status <openmrs-id>`" response as a blank
      one, and — this is the actual regression test for the vulnerability
      — confirm `discourse_integration.get_client().get_trust_level()`
      (mocked) is never called for that invalid input.
- [x] 3.2 In `create_slack_app()`'s `handle_trust_status_command` listener,
      change the ack-time `argument_ok = bool((command.get("text") or
      "").strip())` to `argument_ok = normalize_openmrs_id((command.get(
      "text") or "").strip()) is not None` — per design.md, this is the
      one ack-time check that does NOT get fixed automatically by task
      3.1. Verify with a test in `tests/integration/test_slack_echo_visibility.py`
      asserting a bare (non-in-channel) ack for an invalid-but-non-blank
      `/trust-status` argument.

## 4. Discourse Workflow trigger

- [x] 4.1 In `src/triggers/discourse_workflow.py`'s `build_event()`, after
      confirming `"username" in payload`, validate it with
      `normalize_openmrs_id()` and raise `ValueError` (naming the
      invalid value) if it returns `None` — covering both a blank
      username (which passes the existing presence check but is still
      invalid) and one containing disallowed characters. Use the
      normalized (lowercased) value when constructing the `TriggerEvent`.
      Verify with unit tests in `tests/unit/triggers/test_discourse_workflow.py`
      covering: a valid username (resolves, lowercased), a blank
      username (raises), and an invalid-but-non-blank username (raises).

## 5. Discourse native webhook trigger

- [x] 5.1 In `src/triggers/discourse_webhook.py`'s `build_event()`, after
      getting `openmrs_id` back from either parser (`_parse_user_promoted`
      or `_parse_user_badge_event`), validate it once with
      `normalize_openmrs_id()` and raise `ValueError` if it returns
      `None`, before constructing the `TriggerEvent` — per design.md,
      centralized here rather than duplicated inside each parser. Use
      the normalized value when constructing the `TriggerEvent`. Verify
      with unit tests in `tests/unit/triggers/test_discourse_webhook.py`
      covering: both event types with a valid username (resolves,
      lowercased) and both with an invalid-but-non-blank username
      (raises) — a blank username is already covered by each parser's
      existing "missing/empty" check, confirm those still pass unchanged.

## 6. Full-suite verification

- [x] 6.1 Run the full test suite (`pytest`) and confirm it passes. No
      existing test fixtures are expected to need updating (confirmed
      by surveying every username/openmrs_id literal in the existing
      suite during this change's proposal — all are already lowercase
      and within the new allow-list), so a failure here indicates
      something this task list missed, not an expected fixture update.

## Workflow follow-up

- Live-verify, against the real Discourse instance (carefully, in a
  way that doesn't actually probe a sensitive admin path — e.g. just
  confirm `/trust-status ../`  or similar gets the "Usage: ..." usage
  hint instead of ever reaching Discourse) that the SSRF is closed.
- Archive this change once implementation and live verification are
  complete, then continue to Batch C (rate limiter correctness +
  exposure) per the approved plan at
  /Users/bmamlin/.claude/plans/squishy-soaring-thimble.md.
