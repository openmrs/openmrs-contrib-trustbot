# Proposal

## Why

A security review, independently verified, found three related
correctness/integrity gaps in the audit trail and Keycloak group
provisioning — none directly attacker-exploitable, but each weakens the
trustworthiness of the one record ITSM relies on to answer "what
happened and why":

1. **Issuer identity is only the mutable Slack display name.**
   `src/triggers/slack.py`'s `build_trust_event()`/`build_revoke_event()`
   set `source=command.get("user_name")` — Slack's own docs note this
   field can change — as the *only* issuer-identifying value, threaded
   to `audit_log.trigger_src`. If a Slack user renames themselves later,
   historical rows referencing the old name become hard to trace back
   to the actual account.
2. **An audit write failure can silently drop subsequent actions.**
   `src/engine/evaluator.py`'s `execute_rule()` calls `record_event(...)`
   with no exception handling. If that insert itself fails (disk full,
   lock timeout), the exception propagates out of the `for action in
   rule.actions:` loop — so a rule with two actions (e.g.
   `keycloak_add_groups` then `slack_notify`) silently never runs its
   second action if the first action's audit write fails, and the
   mutation the first action already made stands with no record at all.
3. **Group membership is matched by bare name, not full path.**
   `src/integrations/keycloak.py`'s membership check compares leaf
   *names* only. A same-named subgroup elsewhere in the realm (e.g.
   `/some-other-parent/jira-users` vs. this project's real top-level
   `/jira-users`) would be indistinguishable from the intended group,
   causing a false no-op on grant or a falsely-reported removal.

## What Changes

- `TriggerEvent` gains `source_id: str | None = None`. `build_trust_event()`/
  `build_revoke_event()` populate it from Slack's stable `user_id`
  (alongside the existing, still-populated, human-readable
  `source`/`user_name` — not a replacement). Discourse-triggered events
  have no analogous per-event issuer and leave it `None`.
- `audit_log` gains a new nullable `trigger_src_id` column, threaded
  through `record_event()`, `get_recent_events()`, and
  `get_recent_activity()`. **Purely a backend forensic field** — no
  change to what `/trust-status` or `/trust-activity` display to users.
  A new migration step in `get_connection()` adds the column to an
  existing on-disk database that predates it (SQLite has no `ALTER
  TABLE ... ADD COLUMN IF NOT EXISTS`; this checks `PRAGMA table_info`
  first).
- `execute_rule()` wraps only the `record_event(...)` call in its own
  try/except, logging at ERROR level with full context on failure, then
  continuing to the next action regardless — the mutation already
  happened and the caller still needs an accurate `ActionResult` to
  build its response from, audit-layer failure or not.
- `src/integrations/keycloak.py`'s `_group_names_for_user_id()` is
  renamed `_user_groups()` and returns the raw Keycloak group
  representations (one API call, as today) instead of extracting only
  `name`. `get_user_groups()`'s public, user-facing return value is
  unchanged (still bare leaf names). `add_user_to_groups()`/
  `remove_user_from_groups()` now build their membership-check set from
  each group's `path`, compared against `f"/{group_name}"` — the same
  leading-slash convention the existing `get_group_by_path()` mutation
  call already uses, just now also applied to the *check*. No
  `rules.yaml` schema change.

## Capabilities

### Modified Capabilities
- `slack-trust-command`, `slack-revoke-command`: "Command issuer
  identity is captured" gains the stable Slack user ID alongside the
  existing username.
- `rules-engine`: "Every attempted action is audited" gains a
  requirement that an audit write failure doesn't block subsequent
  actions in the same rule.
- `audit-log`: "Every attempted action is recorded" lists the new
  column; a new requirement describes what happens when the write
  itself fails.
- `keycloak-access-provisioning`, `keycloak-access-revocation`: "Adding
  groups is idempotent" / "Removing groups is idempotent" gain a
  scenario clarifying membership is matched by full path.

## Impact

- `src/engine/models.py`: `TriggerEvent.source_id` (new, optional).
- `src/triggers/slack.py`: both builders set `source_id`.
- `src/audit/schema.sql`, `src/audit/db.py`: new column + migration;
  `record_event()`/`get_recent_events()`/`get_recent_activity()` all
  thread it through.
- `src/engine/evaluator.py`: `record_event(...)` call wrapped in
  try/except.
- `src/integrations/keycloak.py`: path-based membership matching.
- `tests/unit/integrations/test_keycloak.py`: every existing mocked
  `get_user_groups` return value (`{"name": "..."}`) needs a `"path"`
  key added, or the fix raises `KeyError` against the test doubles —
  confirmed by reading the file in full; roughly a dozen occurrences.
- `tests/unit/audit/test_db.py`, `tests/unit/engine/test_evaluator.py`,
  `tests/unit/triggers/test_slack.py`: new tests added; no existing
  test needs changing (`trigger_src_id`/`source_id` are new, optional,
  default-`None` additions).
