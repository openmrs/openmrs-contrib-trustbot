# Spec Delta

## MODIFIED Requirements

### Requirement: The response reports current access and recent history
For a target OpenMRS ID that exists in Keycloak, the system SHALL respond
in Slack with: the OpenMRS ID, its current Keycloak group memberships
(the community-access-relevant groups), its current Discourse trust
level, and a summary of its most recent audit log entries (action,
trigger, timestamp, and outcome). This response is posted in-channel —
see `slack-response-visibility`. The OpenMRS ID is subject to the
`openmrs-id-validation` capability's format check before reaching
Keycloak or Discourse at all.

#### Scenario: Status requested for an existing user
- **WHEN** a `/trust-status <openmrs-id>` command passes authorization
  checks and the target OpenMRS ID exists in Keycloak
- **THEN** the response includes the OpenMRS ID, its current Keycloak
  group memberships, its current Discourse trust level, and a summary of
  its most recent audit log entries
