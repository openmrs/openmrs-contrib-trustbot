# Design

## Context

See proposal.md for motivation. `src/actions/slack_notify.py`'s
`notify()` currently builds its substitution mapping with a single
key: `Template(action.message).substitute(openmrs_id=event.openmrs_id)`.
`src/integrations/slack_notify.py` already has one module-level
singleton read by `notify()` — `_default_channel`, set once at startup
via `set_default_channel()` and required (raises `RuntimeError` if read
before set). This change adds two more singletons of the same shape,
`_discourse_base_url` and `_keycloak_base_url`, sourced from
`config.discourse.base_url` and `config.keycloak.base_url` — both
already required (non-optional) fields on their respective config
models, so there's no startup path where either would be unavailable.

## Goals / Non-Goals

**Goals:**
- Make both `discourse.base_url` and `keycloak.base_url` available to
  a `slack_notify` message template without changing `${openmrs_id}`'s
  existing behavior.
- Keep the same "fail loudly on an unrecognized placeholder" behavior
  for any placeholder still not in the mapping.
- Treat both new placeholders identically — same singleton shape, same
  always-required treatment — so there's one pattern to learn, not two.

**Non-Goals:**
- Normalizing either base URL (e.g. stripping/adding a trailing slash)
  — both are already documented and used elsewhere (e.g.
  `src/integrations/discourse.py`, `src/integrations/keycloak.py`) as
  a bare origin with no trailing slash (`"https://talk.openmrs.org"`,
  `"https://id.openmrs.org"`); a rule author composes the full path
  themselves, e.g. `${discourse_base_url}/u/${openmrs_id}`.
- A per-user Keycloak profile URL analogous to Discourse's `/u/<username>`
  path — Keycloak's admin console has no simple, documented per-user
  URL scheme this project can assume; `${keycloak_base_url}` links to
  the Keycloak instance itself, which a rule author can combine with
  their own realm/console path if they have one in mind.
- Making every config value available to every action's templates —
  these are two specific, requested values, not a general templating
  overhaul.

## Decisions

### Both base URLs are always in the substitution mapping, not conditionally included
`notify()` will always pass `discourse_base_url=get_discourse_base_url()`
and `keycloak_base_url=get_keycloak_base_url()` to `Template.substitute()`,
regardless of whether a given rule's `message` actually references
either placeholder — mirroring how `_default_channel` is already
always required and always read (`get_default_channel()` raises if
unset, with no "only if needed" branch). The alternative — only
fetching a value when the template references it — would need parsing
the template ahead of `substitute()` just to decide whether to call
each getter, adding a branch for no real benefit: both values are
cheap to obtain (in-process module globals, not network calls) and
non-secret, so there's no cost to always having them set.

### Flat placeholder names: `discourse_base_url`/`keycloak_base_url`, not dotted
Python's `string.Template` only recognizes placeholder names that are
valid Python identifiers (letters, digits, underscores) — a dot isn't
one, so `${discourse.base_url}`/`${keycloak.base_url}` aren't
expressible with the `Template` class this code already uses. The flat
names (no dots) are the only option without switching away from
`string.Template` altogether, which isn't warranted for two more keys.

### Both setters always called at startup, required like the default channel
`src/main.py` calls `set_discourse_base_url(config.discourse.base_url)`
and `set_keycloak_base_url(config.keycloak.base_url)` unconditionally
at startup, next to the existing `set_default_channel()` call — both
source config fields are already required, so there's no startup path
where either would be unavailable.

## Risks / Trade-offs

- **Existing test fixtures that construct a `notify()` call without
  calling both new setters first will start raising `RuntimeError`** →
  Mitigated by updating `tests/unit/actions/test_slack_notify.py`'s
  autouse fixture to call `set_discourse_base_url(...)` and
  `set_keycloak_base_url(...)` alongside its existing
  `set_default_channel(...)` call, and resetting both new module
  globals in both `test_slack_notify.py` files' teardown — the same
  pattern those fixtures already follow for `_default_channel`.

## Migration Plan

1. Deploy this change's code. No `config.yaml` change is required —
   `discourse.base_url` and `keycloak.base_url` already exist and are
   already required.
2. Optionally update `rules.yaml` to use `${discourse_base_url}` and/or
   `${keycloak_base_url}` in any `slack_notify` message that wants a
   link; existing messages using only `${openmrs_id}` are unaffected.

Rollback: reverting the code is safe — no schema or config change to
undo.
