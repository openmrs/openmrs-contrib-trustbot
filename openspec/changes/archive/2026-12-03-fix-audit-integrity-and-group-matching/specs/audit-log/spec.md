# Spec Delta

## MODIFIED Requirements

### Requirement: Every attempted action is recorded
The system SHALL append exactly one row to the `audit_log` table for every
rule action it attempts, regardless of whether the outcome was a success,
a no-op, or a failure.

#### Scenario: Action attempted
- **WHEN** a matched rule's action is executed
- **THEN** one `audit_log` row is written capturing timestamp (ISO 8601
  UTC), `openmrs_id`, `trigger`, `trigger_src`, `trigger_src_id`,
  `rule_name`, `action`, `action_detail`, `status`, and `detail`

## ADDED Requirements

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
