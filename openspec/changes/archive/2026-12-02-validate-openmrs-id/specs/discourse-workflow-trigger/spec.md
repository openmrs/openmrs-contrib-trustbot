# Spec Delta

## MODIFIED Requirements

### Requirement: The payload's top-level `username` identifies the target
The system SHALL use the payload's top-level `username` field as the
target OpenMRS ID, subject to the `openmrs-id-validation` capability's
format check. A payload missing this field, or whose value fails that
check, SHALL be rejected.

#### Scenario: Payload includes username
- **WHEN** a validly-signed, routed request's JSON payload includes a
  top-level `username` field that passes the `openmrs-id-validation`
  capability's format check
- **THEN** the system evaluates matching `type: workflow` rules using
  that value as the target OpenMRS ID, with the rest of the payload
  available to the triggered action

#### Scenario: Payload is missing username
- **WHEN** a validly-signed, routed request's JSON payload has no
  top-level `username` field, or the body is not valid JSON
- **THEN** the service rejects the request with an HTTP 400 response
  and takes no further action

#### Scenario: Payload's username fails the format check
- **WHEN** a validly-signed, routed request's JSON payload has a
  top-level `username` field present but it fails the
  `openmrs-id-validation` capability's format check — including a
  blank value, which passes the presence check above but not this one
- **THEN** the service rejects the request with an HTTP 400 response
  and takes no further action
