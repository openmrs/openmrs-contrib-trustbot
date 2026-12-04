# Spec Delta

## MODIFIED Requirements

### Requirement: Command issuer identity is captured
For every `/trust-revoke` command that passes authorization checks, the
system SHALL capture the issuing Slack username, the issuing Slack
user's stable ID, the target OpenMRS ID, the timestamp, and the
outcome, as part of the audit trail for that rule evaluation.

#### Scenario: Any authorized /trust-revoke command
- **WHEN** a `/trust-revoke` command passes signature verification and
  channel restriction
- **THEN** the resulting audit record's trigger source identifies the
  issuing Slack username, and a separate field identifies the issuing
  Slack user's stable ID — unlike the username, which a user can
  change later
