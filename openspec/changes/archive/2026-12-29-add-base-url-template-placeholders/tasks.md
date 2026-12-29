# Tasks

## 1. Add the `discourse_base_url`/`keycloak_base_url` singletons

- [x] 1.1 Add `set_discourse_base_url()`/`get_discourse_base_url()` and
      `set_keycloak_base_url()`/`get_keycloak_base_url()` to
      `src/integrations/slack_notify.py`, mirroring the existing
      `set_default_channel()`/`get_default_channel()` pair exactly for
      each (module-level `_discourse_base_url: str | None = None` /
      `_keycloak_base_url: str | None = None`, a setter each, and a
      getter each that raises `RuntimeError` with a "not initialized"
      message if read before set). Verify with new unit tests in
      `tests/unit/integrations/test_slack_notify.py` mirroring the
      existing default-channel tests, for both: calling the getter
      before the setter raises `RuntimeError`; after calling the
      setter with a sample URL, the getter returns it. Add
      `slack_notify._discourse_base_url = None` and
      `slack_notify._keycloak_base_url = None` to the file's
      `reset_module_state` autouse fixture's teardown, alongside the
      existing `_client`/`_default_channel` resets.

## 2. Wire both into `notify()` and startup

- [x] 2.1 In `src/actions/slack_notify.py`'s `notify()`, add
      `discourse_base_url=slack_notify_integration.get_discourse_base_url()`
      and `keycloak_base_url=slack_notify_integration.get_keycloak_base_url()`
      to the `Template(action.message).substitute(...)` call, alongside
      the existing `openmrs_id=event.openmrs_id`. In `src/main.py`,
      call `slack_notify_integration.set_discourse_base_url(config.discourse.base_url)`
      and `slack_notify_integration.set_keycloak_base_url(config.keycloak.base_url)`
      once at startup, next to the existing `set_default_channel()`
      call. Update `tests/unit/actions/test_slack_notify.py`'s
      `reset_module_state` autouse fixture to also call
      `slack_notify_integration.set_discourse_base_url("https://talk.openmrs.org")`
      and `slack_notify_integration.set_keycloak_base_url("https://id.openmrs.org")`
      in its setup (mirroring the existing `set_default_channel("C_DEFAULT")`
      call) and reset both `slack_notify_integration._discourse_base_url = None`
      and `slack_notify_integration._keycloak_base_url = None` in its
      teardown, so every existing test in that file keeps passing with
      `notify()` now always reading both singletons. Verify with two
      new tests: a message using `${discourse_base_url}/u/${openmrs_id}`
      renders correctly (e.g. `"https://talk.openmrs.org/u/jdoe"` for
      OpenMRS ID `jdoe`), and a message using `${keycloak_base_url}`
      renders correctly (e.g. `"https://id.openmrs.org"`); confirm the
      existing `test_unknown_placeholder_fails_without_calling_slack`
      test (which uses `${bogus}`, an unrelated unknown placeholder)
      still passes unchanged.

## 3. Documentation

- [x] 3.1 Update `openspec/specs/config-schema.md`'s "`slack_notify`
      action" section to document `${discourse_base_url}` and
      `${keycloak_base_url}` alongside `${openmrs_id}`, with a short
      example of each (a message linking to the user's Discourse
      profile, and one linking to Keycloak).
- [x] 3.2 Update the `slack_notify` `message` value on the "Grant
      community edit access" (trusted Workflow) and "Revoke community
      edit access" (untrusted Workflow) rules in both
      `config/rules.example.yaml` and the user's local, gitignored
      `config/rules.yaml`, so the username links to
      `${discourse_base_url}/u/${openmrs_id}` using Slack's `<url|label>`
      link syntax (e.g. `"<${discourse_base_url}/u/${openmrs_id}|${openmrs_id}>
      trusted by OpenMRS Talk"`), so tapping the name in Slack opens
      the subject's Discourse profile. Keep both files' rule structure
      identical to each other (same convention as every other rule),
      updating only these two rules' `message` values and any comment
      explaining `slack_notify`'s placeholders. Verify by reading both
      files back, confirming the wording is accurate, the YAML still
      parses (`python -c "import yaml;
      yaml.safe_load(open('config/rules.example.yaml'))"`, same for
      `rules.yaml`), and the two files' enabled rules remain
      structurally identical (same check used for the Smart Developer
      badge rule addition).

## 4. Full-suite verification

- [x] 4.1 Run the full test suite (`pytest`) and confirm it passes,
      including every test updated or added above. Found and fixed one
      additional ripple effect the full-suite run surfaced, not
      enumerated in task 2.1 since it's in neither
      `test_slack_notify.py` file:
      `tests/integration/test_rule_with_two_actions.py::test_both_actions_run_and_are_recorded`
      exercises `notify()` through the real `evaluator.execute_rule()`
      with a working Slack client but had only called
      `set_default_channel()`, not the two new setters — updated its
      `reset_clients` fixture and test body to also call
      `set_discourse_base_url()`/`set_keycloak_base_url()`, matching
      the pattern already applied to the other two test files. This
      is exactly the risk design.md's "Risks / Trade-offs" section
      already flagged, just in one more file than enumerated.

## Workflow follow-up

- Archive this change once implementation is confirmed, syncing the
  `slack-notifications` delta spec to the main spec.
- Task 3.2 already updates the user's local `config/rules.yaml` to use
  `${discourse_base_url}` in the trust/untrust Workflow rules'
  messages. Using `${keycloak_base_url}` anywhere is still optional
  and left for the user to adopt later, since no rule currently has an
  obvious use for it.
