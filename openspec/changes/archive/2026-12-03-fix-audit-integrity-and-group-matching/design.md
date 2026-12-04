# Design

## Context

Three independent, confirmed-by-reading-the-code gaps, bundled because
they share a theme ("the audit trail and the group-matching logic
should be trustworthy, not just functional") rather than a root cause.

**Issuer identity:** `src/triggers/slack.py`'s `build_trust_event()`/
`build_revoke_event()` set `source=command.get("user_name")` only.
Slack's own slash-command payload also includes `user_id` (a stable,
per-workspace identifier that doesn't change when a user renames
themselves), currently unused.

**Audit write resilience:** `src/engine/evaluator.py`'s
`execute_rule()` iterates `rule.actions`, calling `record_event(...)`
unconditionally after each action executes, with no exception
handling around that call specifically (exceptions from the *action
executor itself* are already caught, per the existing `except
Exception as exc:` around `executor(action, event, dry_run)` — this
gap is specifically about the audit write that follows).

**Group matching:** `src/integrations/keycloak.py`'s
`_group_names_for_user_id()` calls python-keycloak's
`get_user_groups()` (confirmed via reading the installed library:
`GET /admin/realms/{realm}/users/{id}/groups` with
`briefRepresentation=true`) and keeps only `group["name"]`. Keycloak's
`GroupRepresentation` includes `path` even in brief form per its
documented shape — **this specific assumption should be live-verified
against the real production Keycloak instance during testing**,
consistent with this project's established practice for
platform-behavior assumptions (the Discourse payload-shape surprises
earlier in this project's history are exactly why). Confirmed by
reading `tests/unit/integrations/test_keycloak.py` in full: every
existing test's mocked `get_user_groups` return value is a bare
`{"name": "..."}` dict with no `"path"` key — switching to path-based
matching will raise `KeyError` against every one of them unless
updated.

## Goals / Non-Goals

**Goals:**
- Capture a stable Slack issuer ID alongside the existing display name,
  without changing anything currently displayed to users.
- Make an audit-write failure visible (logged loudly) without letting
  it silently truncate a rule's remaining actions.
- Make Keycloak group-membership checks unambiguous with respect to
  realm hierarchy, without any `rules.yaml` schema change.

**Non-Goals:**
- Changing what `/trust-status` or `/trust-activity` display. The new
  `trigger_src_id`/`source_id` fields are backend-only in this change.
- A general audit-log schema versioning/migration framework. One
  column, one migration check, added directly in `get_connection()` —
  not a new abstraction.
- Changing `rules.yaml`'s `groups:` configuration format to accept
  full paths. Configured names stay bare leaf names, assumed
  top-level, exactly as today; only the internal membership *check*
  changes.

## Decisions

### `source_id` alongside `source`, not instead of it
`TriggerEvent` gains a new optional field rather than repurposing
`source`. `source` is already displayed in `/trust-activity`'s
human-readable feed (e.g. "alice issued `/trust jdoe`"); switching it
to a Slack user ID would make every existing rendered line less
readable for no benefit. The new field is purely additive — unused by
any existing display logic, read only by the audit layer.

### One migration check in `get_connection()`, not a schema-version table
Confirmed by direct experiment: SQLite has no `ALTER TABLE ... ADD
COLUMN IF NOT EXISTS` — that syntax is Postgres/MySQL-only and raises a
syntax error. The idiomatic SQLite approach, and the one used here:
query `PRAGMA table_info(audit_log)` for the current column set, and
run `ALTER TABLE audit_log ADD COLUMN trigger_src_id TEXT` only if it's
missing. `schema.sql`'s `CREATE TABLE IF NOT EXISTS` is updated to
include the column directly, so a fresh install never needs the
migration path at all; the check in `get_connection()` exists purely
for an already-running deployment's existing `audit.db` file. This
runs once at startup (`get_connection()` is called once, not
per-request), so its cost is irrelevant.

### Wrap only the `record_event()` call, not the whole loop body
The existing `except Exception as exc:` around the executor call
already isolates one action's own failure from the next. A second,
narrower try/except specifically around `record_event(...)` is added
rather than widening the existing one, so a bug in this new error path
can't accidentally swallow an executor's own exception handling —
they're independent failure domains (the action succeeding or failing
vs. the audit write succeeding or failing) and are kept as independent
code paths.

### `_user_groups()` returns raw dicts; callers decide names vs. paths
Rather than adding a second, parallel path-fetching method
(duplicating the Keycloak API call), the existing
`_group_names_for_user_id()` is renamed `_user_groups()` and returns
the raw list of group representations from the one API call already
being made. `get_user_groups()` (public, used by `/trust-status`'s
display) extracts `name` from each; `add_user_to_groups()`/
`remove_user_from_groups()` extract `path` for their membership-check
set, compared against `f"/{group_name}"` — mirroring the leading-slash
convention the existing `get_group_by_path(f"/{group_name}")` mutation
call already uses. One API call per operation, as today; no new
network round-trips.

## Risks / Trade-offs

- **The `path` field assumption is unverified against a live Keycloak
  instance from here** → Flagged explicitly for live verification
  during apply/testing, per this project's established practice;
  if wrong, the fix is adding one extra `get_group_by_path()`-style
  lookup per group to resolve paths explicitly, not a redesign.
- **A dozen existing Keycloak test mocks need updating** → Confirmed
  by direct enumeration during propose; each gets a `"path"` key added
  to its existing `{"name": ...}` dict, a mechanical, low-risk change
  per occurrence.
- **Adding a column to a live `audit_log` table in production** →
  Mitigated by SQLite's `ALTER TABLE ADD COLUMN` being a fast,
  non-rewriting metadata-only operation for a nullable column with no
  default value requiring backfill; existing rows simply read back
  `NULL` for the new column.

## Migration Plan

1. Deploy this change's code. `get_connection()`'s migration check runs
   automatically on next startup, adding `trigger_src_id` to any
   existing `audit_log` table that predates it — no manual SQL, no
   downtime beyond the normal restart.
2. No `config.yaml`/`rules.yaml` changes needed for any of the three
   fixes.
3. Live-verify, against the real Keycloak instance, that
   `get_user_groups()`'s response actually includes `path` (per the
   Risk above) — if it doesn't, the design's path-based comparison
   would need an explicit per-group path lookup instead, a small,
   contained follow-up rather than a redesign.

Rollback: reverting the code is safe — the new `trigger_src_id` column
is simply unused by older code (SQLite tolerates extra columns an
`INSERT` statement doesn't reference), and no other reversible-destructive
step is involved.
