# Spec Delta

## ADDED Requirements

### Requirement: An audit write failure does not block subsequent actions
If writing a matched rule's action outcome to the audit log itself
fails, the system SHALL log the failure (with enough detail to
manually reconstruct the row that should have been written) and SHALL
continue evaluating any remaining actions for that rule — an
audit-layer failure SHALL NOT prevent an unrelated, otherwise-would-succeed
action from executing.

#### Scenario: An earlier action's audit write fails
- **WHEN** a matched rule has two or more actions and the audit write
  for an earlier action's outcome fails
- **THEN** the system logs that failure and still executes the rule's
  remaining actions, rather than aborting the rest of the rule

#### Scenario: The caller still receives an accurate outcome
- **WHEN** an action's audit write fails
- **THEN** the action's own result (success, no-op, failure, or
  dry-run) is still returned to the caller unchanged — the audit
  failure does not turn a successful action into a reported failure
