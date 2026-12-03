# discourse-workflow-trigger Specification

## Purpose

Lets `rules.yaml` react to any Discourse Workflow's HTTP action by name
— `type: workflow, name: <workflow-name>` — so which Workflow maps to
which action is declarative rule data, not a single hardcoded value
baked into service config and enforced in code.

## Requirements

### Requirement: Workflow signature is verified before any other processing
The system SHALL verify a Workflow request's HMAC-SHA256 signature (the
`X-Discourse-Workflow-Signature` header, in `sha256=<hex-digest>` form,
computed over the raw request body using the configured
`DISCOURSE_WORKFLOW_SECRET`) before taking any other action, including
before reading the workflow name or parsing the payload. An invalid or
missing signature SHALL be logged at WARNING level or above.

#### Scenario: Invalid or missing signature
- **WHEN** an incoming Workflow request's signature does not validate
  against `DISCOURSE_WORKFLOW_SECRET`
- **THEN** the service rejects the request with an HTTP 403 response,
  logs the rejection at WARNING level, and takes no further action

### Requirement: Any workflow name is accepted and routed by name
The system SHALL accept a validly-signed request bearing any
`X-Discourse-Workflow` header value — there is no single hardcoded
accepted name. The header's value becomes the event's `name`, used to
match `type: workflow` triggers in `rules.yaml`, but SHALL be
cross-checked against the signed payload's own `workflow` field — see
the scenario below for why.

#### Scenario: Request from a workflow referenced by a rule
- **WHEN** a validly-signed request's `X-Discourse-Workflow` header
  value matches both the signed payload's `workflow` field and the
  `name` of a `type: workflow` trigger in an enabled rule
- **THEN** the system evaluates that rule against the request's payload

#### Scenario: Request from a workflow no rule references
- **WHEN** a validly-signed request's `X-Discourse-Workflow` header
  value matches the signed payload's `workflow` field, but does not
  match any configured rule's `type: workflow` trigger
- **THEN** the service responds HTTP 200 (per "The service acknowledges
  the request's outcome") and takes no action — the same behavior as
  any other event no rule matches

#### Scenario: Header and signed payload disagree on the workflow name
- **WHEN** a validly-signed request's `X-Discourse-Workflow` header
  value does not match the signed payload's `workflow` field
- **THEN** the service rejects the request with an HTTP 400 response
  and takes no further action, regardless of whether either name alone
  would match a configured rule — since the header alone is not covered
  by the signature and could otherwise be swapped on a captured request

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

### Requirement: The service acknowledges the request's outcome
The system SHALL respond with HTTP 200 when a request is accepted and
processed (regardless of whether any rule matched); HTTP 403 when
signature verification fails; and HTTP 400 for a malformed or
unparseable payload, a `workflow`/header mismatch, a missing or invalid
`timestamp` field, or a `timestamp` outside the configured replay
window.

#### Scenario: Accepted request
- **WHEN** a request passes signature verification, payload parsing,
  the `workflow` cross-check, and the replay-window check
- **THEN** the service responds with HTTP 200, whether or not any rule
  matched

#### Scenario: Rejected request
- **WHEN** a request fails signature verification, payload parsing, the
  `workflow` cross-check, or the replay-window check
- **THEN** the service responds with HTTP 403 (signature) or HTTP 400
  (every other case) respectively

### Requirement: The signed payload's workflow and timestamp are both required
Every Workflow request's JSON payload SHALL include a top-level
`workflow` field and a top-level `timestamp` field (ISO 8601), both
covered by the existing signature since they are part of the signed
body. A payload missing either field, or whose `timestamp` is not a
valid ISO 8601 string, SHALL be rejected with HTTP 400, checked before
the `workflow`/header cross-check and replay-window requirements, both
of which depend on these fields being well-formed.

#### Scenario: Payload missing workflow
- **WHEN** a validly-signed request's JSON payload has no top-level
  `workflow` field
- **THEN** the service rejects the request with an HTTP 400 response

#### Scenario: Payload missing or malformed timestamp
- **WHEN** a validly-signed request's JSON payload has no top-level
  `timestamp` field, or that field is not a valid ISO 8601 string
- **THEN** the service rejects the request with an HTTP 400 response

### Requirement: Stale requests are rejected within a configurable replay window
A validly-signed, well-formed request whose signed `timestamp` falls
outside `config.yaml`'s `discourse.replay_window_seconds` (past or
future, default 300) relative to the service's current time SHALL be
rejected with HTTP 400, closing indefinite replay of an old captured
request — this matters once a grant rule and a revoke rule can both
reference the same Workflow mechanism, since an old `trusted` replay
could otherwise silently undo a legitimate later revoke.

#### Scenario: Timestamp within the window
- **WHEN** a validly-signed request's `timestamp` is within the
  configured replay window of the service's current time
- **THEN** the request proceeds to workflow-name routing as normal

#### Scenario: Timestamp outside the window
- **WHEN** a validly-signed request's `timestamp` is older or newer
  than the configured replay window allows
- **THEN** the service rejects the request with an HTTP 400 response,
  regardless of whether its signature and `workflow` field are
  otherwise valid
