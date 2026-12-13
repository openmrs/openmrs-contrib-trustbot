# Tasks

## 1. Change the default minimum promotion trust level from 2 to 1

- [x] 1.1 Change `minimum_promotion_trust_level`'s default from `2` to
      `1` in all three places it's defined: `src/config.py`'s
      `DiscourseConfig`, `src/triggers/discourse_webhook.py`'s
      `build_event()`, and `src/api/webhooks.py`'s `WebhookContext`
      dataclass field and `create_webhooks_router()`'s parameter.
      Rename `tests/unit/test_config.py`'s
      `test_discourse_minimum_promotion_trust_level_defaults_to_2_when_absent`
      to `..._defaults_to_1_when_absent` and update its assertion to
      `== 1`. Verify with `pytest tests/unit/test_config.py
      tests/unit/triggers/test_discourse_webhook.py
      tests/unit/api/test_webhooks.py` — confirm no other test assumed
      the old default (the two existing tests in
      `test_discourse_webhook.py` that cover minimum-trust-level
      behavior already pass `minimum_promotion_trust_level=2`
      explicitly, so they're unaffected).

## 2. Update rules.example.yaml wording

- [x] 2.1 In `config/rules.example.yaml`, rename `"Grant community edit
      access (Discourse TL2)"` to `"Grant community edit access"` and
      `"Revoke community edit access (Discourse TL drop)"` to `"Revoke
      community edit access"`, and update both rules' comment blocks
      to drop the trust-level-specific wording — mirroring
      `config/rules.yaml`'s already-updated wording for the same two
      rules. Update the commented-out `user_promoted` webhook rule's
      comment: change "default 2" to "default 1", and remove the "e.g.
      TL0→TL1" below-minimum example (TL1 is no longer below the new
      default, so it's no longer an illustrative example of the
      below-minimum case). Verify by confirming the enabled rules'
      `name`/`triggers`/`actions` structure in `rules.example.yaml`
      matches `rules.yaml`'s (only the extra commented-out
      `user_promoted` rule and top-of-file example-file preamble
      should differ).

## 3. Update specs and documentation

- [x] 3.1 In `openspec/specs/config-schema.md`, change the documented
      default for `minimum_promotion_trust_level` from `2` to `1` and
      update its comment accordingly. Verify by confirming the
      documented default matches `src/config.py`'s actual default
      (task 1.1).
- [x] 3.2 In `openspec/specs/overview.md`, remove the remaining
      TL2-specific wording: the `"Grant community edit access at
      Discourse TL2"` rule name in the §4 YAML snippet, the `"Discourse
      trust level ≥ 2"` row in the §4.3 MVP Rule Set table, and the two
      "Resolved" open-question entries (§8, items 1 and 4) that state
      "Discourse Trust Level ≥ 2" / "the Discourse TL2 rule" as settled
      fact — reword all four to describe a configurable Discourse
      Workflow/webhook trigger rather than a specific trust-level
      threshold. Verify with `grep -rn "TL2\|trust level ≥ 2\|Trust
      Level ≥ 2" openspec/specs/overview.md` returning no matches.
- [x] 3.3 Run `openspec validate --specs --strict` and confirm no new
      failures beyond the four pre-existing unrelated warnings (long
      requirement descriptions in `discourse-webhook-trigger`,
      `slack-revoke-command`, `slack-trust-command`,
      `slack-trust-status-command` — confirmed pre-existing before
      this change).

## 4. Full-suite verification

- [x] 4.1 Run the full test suite (`pytest`) and confirm it passes,
      including the renamed test from task 1.1. Found and fixed two
      additional breakages the full-suite run surfaced (not caught by
      the narrower per-task test runs, since neither matched the
      literal strings searched for during propose):
      `tests/unit/engine/test_loader.py::test_load_rules_parses_example_file`
      asserted the old rule name `"Grant community edit access
      (Discourse TL2)"` (updated to `"Grant community edit access"`,
      matching task 2.1's rename), and
      `tests/integration/test_discourse_webhook_flow.py::test_sub_threshold_promotion_returns_200_without_action`
      relied on the old default (2) to make `trust_level=1` a
      below-minimum example — updated `make_client()` to accept an
      optional `minimum_promotion_trust_level` override, and the test
      now explicitly configures `minimum_promotion_trust_level=2` to
      demonstrate a deployment that raises the minimum above the new
      default, rather than relying on the default itself to produce a
      below-threshold case.

## Workflow follow-up

- Archive this change once implementation is confirmed, syncing the
  `discourse-webhook-trigger` delta spec to the main spec.
- Report back to the user any remaining trust-level-2 assumption found
  during this work that fell outside this change's explicit scope
  (none identified during propose — the full-repo grep for
  `trust level`/`trust_level`/`TL2`/`minimum_promotion` found only the
  items listed above plus generic, non-threshold-assuming mentions in
  `debug-logging`, `action-outcome-logging`, and
  `slack-trust-status-command` specs and `src/integrations/slack.py`/
  `discourse.py`, which just display the user's current trust level
  and assume no specific threshold).
