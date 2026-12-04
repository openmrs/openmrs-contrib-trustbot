# audit-log Specification

## Purpose

Provides a durable, append-only record of every access-provisioning action
the system attempts, so ITSM can review what happened, when, and why.

## Requirements

### Requirement: Every attempted action is recorded
The system SHALL append exactly one row to the `audit_log` table for every
rule action it attempts, regardless of whether the outcome was a success,
a no-op, or a failure.

#### Scenario: Action attempted
- **WHEN** a matched rule's action is executed
- **THEN** one `audit_log` row is written capturing timestamp (ISO 8601
  UTC), `openmrs_id`, `trigger`, `trigger_src`, `trigger_src_id`,
  `rule_name`, `action`, `action_detail`, `status`, and `detail`

### Requirement: A stable issuer ID is captured alongside the human-readable one
Where the triggering source has a stable identifier distinct from its
human-readable name, the system SHALL record it in a dedicated
`trigger_src_id` column, leaving `trigger_src` as the human-readable
value it already is. Where no such identifier exists for the
triggering source, `trigger_src_id` SHALL be `NULL` — see the
scenarios below for both cases.

#### Scenario: A Slack command's audit row
- **WHEN** an authorized Slack command's matched rule action is
  recorded
- **THEN** the row's `trigger_src` holds the issuing Slack username and
  `trigger_src_id` holds that user's stable Slack user ID

#### Scenario: A Discourse-triggered audit row
- **WHEN** a Discourse-triggered event's matched rule action is
  recorded
- **THEN** the row's `trigger_src_id` is `NULL`, since a Discourse
  trigger has no per-event human issuer to identify

### Requirement: The audit log is append-only
The system SHALL only INSERT new rows into `audit_log`. It SHALL NOT UPDATE
or DELETE any existing row.

#### Scenario: Any audit write
- **WHEN** the system writes to the audit log for any reason
- **THEN** the write is an INSERT of a new row; no existing row is modified
  or removed

### Requirement: Audit data persists across service restarts
The audit database SHALL be stored on the host-mounted `/data` volume so
that its contents survive container restarts and redeployments.

#### Scenario: Service restarts
- **WHEN** the service container is restarted
- **THEN** `audit_log` rows written before the restart are still present
  and queryable afterward

### Requirement: Status is constrained to known outcome values
Every `audit_log` row's `status` column SHALL be one of `success`,
`no_change`, `failure`, or `dry_run`.

#### Scenario: Row is written
- **WHEN** an audit row is written for any action attempt
- **THEN** its `status` value is exactly one of `success`, `no_change`,
  `failure`, or `dry_run`

#### Scenario: Row is written while dry-run mode is active
- **WHEN** an audit row is written for an action evaluated while dry-run
  mode is active
- **THEN** its `status` value is `dry_run`, regardless of what the
  outcome would have been had the action actually executed
