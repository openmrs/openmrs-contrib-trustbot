# Spec Delta

## MODIFIED Requirements

### Requirement: Credentials are never logged, even at DEBUG
The system SHALL exclude the `Authorization` header's value, the
`X-Discourse-Workflow-Signature` and `X-Discourse-Event-Signature`
header values, and Slack's `token` body field from every DEBUG log
entry, regardless of what else that entry logs. This SHALL hold even
when DEBUG logging of headers or request bodies is otherwise enabled.

#### Scenario: Admin request logged at DEBUG
- **WHEN** a `POST /admin/log-level` request is logged at DEBUG level
- **THEN** the log entry does not contain the request's `Authorization`
  header value

#### Scenario: Slack command logged at DEBUG
- **WHEN** a Slack command's body is logged at DEBUG level
- **THEN** the log entry does not contain the body's `token` field value

#### Scenario: Discourse webhook or workflow request logged at DEBUG
- **WHEN** a `POST /webhook/discourse` request is logged at DEBUG level
- **THEN** the log entry does not contain the request's
  `X-Discourse-Workflow-Signature` or `X-Discourse-Event-Signature`
  header value, whichever is present — since either would otherwise let
  anyone who can read a DEBUG log line replay the request under a
  different workflow or event name
