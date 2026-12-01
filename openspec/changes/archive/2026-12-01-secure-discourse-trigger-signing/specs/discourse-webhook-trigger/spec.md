# Spec Delta

## MODIFIED Requirements

### Requirement: user_promoted resolves the target from the serialized user
For a `user_promoted` event, the system SHALL use the payload's
serialized user's `username` field as the target OpenMRS ID, and SHALL
make the user's current `trust_level` available to the triggered
action's payload. A promotion below a configured minimum trust level
(`discourse.minimum_promotion_trust_level`, default 2) SHALL take no
action rather than resolving to the target — see the scenario below.

#### Scenario: Valid user_promoted payload
- **WHEN** a validly-signed `user_promoted` request is routed to a
  matching rule and the payload's `trust_level` meets or exceeds the
  configured minimum
- **THEN** the system evaluates that rule using the payload's resolved
  username as the target OpenMRS ID

#### Scenario: user_promoted payload below the minimum
- **WHEN** a validly-signed `user_promoted` request is routed to a
  matching rule but the payload's `trust_level` is below the configured
  minimum
- **THEN** the service responds HTTP 200 and takes no action, the same
  as for an event name no rule matches — not an error, since a
  below-threshold promotion (e.g. TL0→TL1) is a normal Discourse event
  that simply doesn't meet this rule's intended threshold, not a
  malformed or unresolvable payload
