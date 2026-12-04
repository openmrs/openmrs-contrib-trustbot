# Tasks

## 1. Capture a stable Slack issuer ID

- [x] 1.1 Add `source_id: str | None = None` to `TriggerEvent`
      (`src/engine/models.py`). In `src/triggers/slack.py`'s
      `build_trust_event()` and `build_revoke_event()`, set
      `source_id=command.get("user_id")` alongside the existing
      `source=command.get("user_name")`. Verify with new unit tests in
      `tests/unit/triggers/test_slack.py` covering: a command with
      `user_id` present (both fields populated correctly), and a
      command with no `user_id` key (`source_id` is `None`, existing
      `source`-only tests remain passing unchanged).

## 2. Thread the stable ID through to the audit log

- [x] 2.1 Add `trigger_src_id TEXT` to `audit_log`'s `CREATE TABLE`
      statement in `src/audit/schema.sql` (for fresh installs). In
      `src/audit/db.py`'s `get_connection()`, after the existing
      `executescript()`/commit, check `PRAGMA table_info(audit_log)`
      for an existing deployment missing the column and run `ALTER
      TABLE audit_log ADD COLUMN trigger_src_id TEXT` if so (SQLite has
      no `ADD COLUMN IF NOT EXISTS` — confirmed by direct experiment).
      Verify with a unit test in `tests/unit/audit/test_db.py` that
      opens a connection against a pre-existing `audit.db` file created
      with the OLD schema (no `trigger_src_id` column) and confirms
      `get_connection()` adds it without error, and that a fresh
      `get_connection()` against a brand-new file already has the
      column (no migration path exercised).
- [x] 2.2 Add an optional `trigger_src_id: str | None = None` parameter
      to `record_event()`, include it in the `INSERT`. Add it to the
      `SELECT` lists (and returned dicts) in `get_recent_events()` and
      `get_recent_activity()`. Verify with unit tests in
      `tests/unit/audit/test_db.py` covering: `record_event()` with
      `trigger_src_id` provided (round-trips correctly through both
      read functions), and the existing calls that omit it (defaults
      to `NULL`, existing tests pass unchanged).
- [x] 2.3 In `src/engine/evaluator.py`'s `execute_rule()`, pass
      `trigger_src_id=event.source_id` to the `record_event(...)` call.
      Verify with a unit test in `tests/unit/engine/test_evaluator.py`
      asserting the audit row's `trigger_src_id` column matches
      `event.source_id` when set.

## 3. Audit write failures don't block subsequent actions

- [x] 3.1 In `src/engine/evaluator.py`'s `execute_rule()`, wrap the
      `record_event(...)` call in its own `try/except Exception`,
      logging at ERROR level (rule name, action type, openmrs_id,
      status, detail) on failure, and continue to `results.append(result)`
      regardless — do not let a write failure propagate out of the
      loop. Verify with a unit test in `tests/unit/engine/test_evaluator.py`
      mirroring the existing `test_execute_rule_records_failure_and_continues_when_executor_raises`
      pattern: a rule with two actions, `record_event` monkeypatched to
      raise every time it's called, asserting both actions' executors
      still run (the loop isn't aborted), both `ActionResult`s are
      still returned to the caller with their real statuses (not
      corrupted by the audit failure), and an ERROR-level log line
      appears for each failed write.

## 4. Match Keycloak group membership by path, not bare name

- [x] 4.1 In `src/integrations/keycloak.py`, rename
      `_group_names_for_user_id()` to `_user_groups()`, returning the
      raw list of group dicts from the one existing
      `self._admin.get_user_groups(user_id)` call (no new API call).
      Update `get_user_groups()` to extract `name` from each (unchanged
      public return value). Update `add_user_to_groups()` and
      `remove_user_from_groups()` to build their membership-check set
      from each group's `path` (`{g["path"] for g in groups}`) and
      compare against `f"/{group_name}"` for each configured group name
      — mirroring the existing `get_group_by_path(f"/{group_name}")"`
      convention already used for the mutation call itself.
- [x] 4.2 Update every existing mocked `get_user_groups` return value in
      `tests/unit/integrations/test_keycloak.py` (confirmed during
      propose: roughly a dozen occurrences, all bare `{"name": "..."}`
      dicts) to also include a `"path": "/<name>"` key, so the fix
      doesn't raise `KeyError` against them. Run the full file and
      confirm every existing test still passes with its original
      assertions unchanged.
- [x] 4.3 Add a new test to `tests/unit/integrations/test_keycloak.py`
      specifically covering the bug this closes: mock
      `get_user_groups` to include a group with a matching leaf
      *name* but a *different* path (e.g. `{"name": "jira-users",
      "path": "/some-other-parent/jira-users"}`) alongside (or instead
      of) the real top-level one, and confirm `add_user_to_groups()`
      still adds the user to the configured top-level group (does not
      treat the differently-pathed membership as satisfying it). Add
      the mirror-image test for `remove_user_from_groups()`.

## 5. Full-suite verification

- [x] 5.1 Run the full test suite (`pytest`) and confirm it passes,
      including every test updated or added above.

## Workflow follow-up

- Live-verify, against the real production Keycloak instance, that
  `get_user_groups()`'s response actually includes a `path` field for
  each group (per design.md's Risk) — e.g. by temporarily logging the
  raw response for one real `/trust-status` lookup, or checking via
  `kcadm.sh` / the Keycloak admin console directly. If it doesn't,
  this needs a small follow-up (an explicit per-group path lookup)
  rather than a redesign.
- Archive this change once implementation and the above are confirmed,
  then continue to Batch E (infra hardening: Dockerfile non-root user,
  disabling /docs in production, rate-limiting /admin/log-level,
  pinning dependencies) per the approved plan at
  /Users/bmamlin/.claude/plans/squishy-soaring-thimble.md.
