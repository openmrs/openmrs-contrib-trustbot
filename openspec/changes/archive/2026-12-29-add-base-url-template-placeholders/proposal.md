# Proposal

## Why

A rule author wants a `slack_notify` message to include a clickable
link to the user's Discourse profile or Keycloak account (e.g.
`<https://talk.openmrs.org/u/${openmrs_id}|${openmrs_id}> trusted by
OpenMRS Talk`). That already works today with the relevant base URL
hardcoded into `rules.yaml`. But hardcoding it duplicates a value
`config.yaml` already holds as the single source of truth for each
system — `discourse.base_url` and `keycloak.base_url` — and if either
ever changes, every rule referencing it in a message would need a
separate edit. Making both available as template placeholders keeps
`rules.yaml` free of values it shouldn't need to know on its own.

## What Changes

- `src/actions/slack_notify.py`'s `notify()` SHALL make two new
  placeholders, `${discourse_base_url}` and `${keycloak_base_url}`,
  available to a `slack_notify` action's `message` template,
  interpolated from `config.yaml`'s `discourse.base_url` and
  `keycloak.base_url` respectively — alongside the existing
  `${openmrs_id}`.
- `src/integrations/slack_notify.py` gains two singleton pairs —
  `set_discourse_base_url()`/`get_discourse_base_url()` and
  `set_keycloak_base_url()`/`get_keycloak_base_url()` — mirroring the
  existing `set_default_channel()`/`get_default_channel()` pattern.
- `src/main.py` calls both setters once at startup, alongside the
  existing `set_default_channel()` call.
- `config/rules.example.yaml`'s `slack_notify` comment and
  `openspec/specs/config-schema.md`'s `slack_notify` action section are
  updated to document both new placeholders.

Note both placeholder names are flat (`discourse_base_url`,
`keycloak_base_url`, no dots) — Python's `string.Template`, which
`notify()` already uses for `${openmrs_id}`, only accepts
valid-identifier placeholder names.

## Capabilities

### Modified Capabilities
- `slack-notifications`: the "A matched rule can post a templated
  Slack message" requirement gains two more supported placeholders,
  `${discourse_base_url}` and `${keycloak_base_url}`.

## Impact

- `src/actions/slack_notify.py`, `src/integrations/slack_notify.py`,
  `src/main.py` — small, additive code change; no new dependency.
- `config/rules.example.yaml`, `openspec/specs/config-schema.md` —
  documentation of the two new placeholders.
- `config/rules.example.yaml` and the user's own local, gitignored
  `config/rules.yaml` — the existing "Grant community edit access" and
  "Revoke community edit access" Workflow-triggered rules' `slack_notify`
  `message` values are updated to link the username to
  `${discourse_base_url}/u/${openmrs_id}`, so tapping a name in Slack
  opens the subject's Discourse profile.
- `tests/unit/actions/test_slack_notify.py`,
  `tests/unit/integrations/test_slack_notify.py` — existing fixtures
  need to also set both new singletons (mirroring how they already set
  the default channel), since `notify()` will always include both in
  its substitution mapping regardless of whether a given message uses
  them (see design.md).
