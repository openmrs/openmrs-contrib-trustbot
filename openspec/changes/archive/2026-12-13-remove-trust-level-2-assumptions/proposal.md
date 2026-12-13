# Proposal

## Why

The OpenMRS Talk Discourse Workflows have changed to fire at Trust
Level 1 instead of Trust Level 2, and `config/rules.yaml` has already
been updated to drop any trust-level-specific wording from Workflow
rule names/comments. Discourse webhooks aren't in active use yet, but
the service still hardcodes a minimum-trust-level default of 2 for the
`user_promoted` webhook path and bakes TL2-specific examples into
`rules.example.yaml`, `README.md`, and the specs. Nothing in this
service should assume reaching/losing trust level 2 specifically —
Workflow rules are already name-based and level-agnostic by design;
the one remaining numeric assumption is the webhook path's default
minimum, which should assume TL1 (the lowest level attainable via
promotion) rather than TL2, consistent with the Workflow side.

## What Changes

- `src/config.py`, `src/triggers/discourse_webhook.py`,
  `src/api/webhooks.py`: change `minimum_promotion_trust_level`'s
  default from `2` to `1` everywhere it's defined.
- `config/rules.example.yaml`: drop `(Discourse TL2)` / `(Discourse TL
  drop)` from rule names and the trust-level-specific wording in their
  comments, mirroring the already-updated `config/rules.yaml`; update
  the commented-out `user_promoted` webhook rule's comment to reflect
  the new default minimum (1, not 2) and drop the now-inapplicable
  "e.g. TL0→TL1 is below the default" example (TL1 is no longer below
  the default).
- `openspec/specs/config-schema.md`: update the documented default for
  `minimum_promotion_trust_level` from 2 to 1.
- `openspec/specs/discourse-webhook-trigger/spec.md`: update the
  `user_promoted` requirement's documented default (2 → 1) and its
  below-minimum scenario's example, which assumed the TL2 default.
- `openspec/specs/overview.md`: remove the remaining TL2-specific rule
  name/table entry/resolved-question wording (`"Grant community edit
  access at Discourse TL2"`, `"Discourse trust level ≥ 2"`, and two
  "Resolved" open-question entries referencing TL2 specifically),
  generalizing to a configurable Discourse Workflow/webhook trigger.

## Capabilities

### Modified Capabilities
- `discourse-webhook-trigger`: the `user_promoted` requirement's
  documented default minimum trust level changes from 2 to 1.

## Impact

- `src/config.py`, `src/triggers/discourse_webhook.py`,
  `src/api/webhooks.py` — one default value changed in three places
  (kept consistent with each other, as today).
- `config/rules.example.yaml`, `README.md` (already updated by the
  user for the Workflow side), `openspec/specs/config-schema.md`,
  `openspec/specs/overview.md` — documentation/example wording only.
- No change to `config/rules.yaml` (already updated) or to any other
  runtime behavior beyond the one default value.
