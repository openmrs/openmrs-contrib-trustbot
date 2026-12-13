# Spec Delta

## MODIFIED Requirements

### Requirement: user_promoted resolves the target from the serialized user
For a `user_promoted` event, the system SHALL use the payload's
serialized user's `username` field as the target OpenMRS ID, subject
to the `openmrs-id-validation` capability's format check, and SHALL
make the user's current `trust_level` available to the triggered
action's payload. A promotion below a configured minimum trust level
(`discourse.minimum_promotion_trust_level`, default 1 — the lowest
trust level attainable via promotion) SHALL take no action rather than
resolving to the target — see the scenario below.

#### Scenario: Valid user_promoted payload
- **WHEN** a validly-signed `user_promoted` request is routed to a
  matching rule, the payload's `trust_level` meets or exceeds the
  configured minimum, and its `username` passes the
  `openmrs-id-validation` capability's format check
- **THEN** the system evaluates that rule using the payload's resolved
  username as the target OpenMRS ID

#### Scenario: user_promoted payload below the minimum
- **WHEN** a validly-signed `user_promoted` request is routed to a
  matching rule but the payload's `trust_level` is below the configured
  minimum
- **THEN** the service responds HTTP 200 and takes no action, the same
  as for an event name no rule matches — not an error, since a
  below-threshold promotion is a normal Discourse event for a
  deployment that configures a minimum above the default, not a
  malformed or unresolvable payload

#### Scenario: user_promoted payload's username fails the format check
- **WHEN** a validly-signed `user_promoted` request is routed to a
  matching rule, the payload's `trust_level` meets or exceeds the
  configured minimum, but its `username` fails the
  `openmrs-id-validation` capability's format check
- **THEN** the service rejects the request with an HTTP 400 response,
  identifying that no target OpenMRS ID could be resolved
