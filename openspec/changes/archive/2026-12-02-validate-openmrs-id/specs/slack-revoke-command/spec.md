# Spec Delta

## MODIFIED Requirements

### Requirement: A valid command triggers rule evaluation
A `/trust-revoke <openmrs-id>` command that passes signature verification
and originates from the trusted channel SHALL cause the system to
evaluate all enabled rules containing a `slack_revoke_command` trigger,
using the given OpenMRS ID as the target, provided that ID satisfies
the `openmrs-id-validation` capability's format check. An OpenMRS ID
that fails that check is never evaluated against any rule — treated
the same as if no OpenMRS ID were given at all.

#### Scenario: Valid command from the trusted channel
- **WHEN** a `/trust-revoke <openmrs-id>` command passes signature
  verification and is issued from the trusted channel
- **THEN** the system evaluates all `slack_revoke_command` rules against
  the given OpenMRS ID and executes the actions of any that match

#### Scenario: OpenMRS ID fails the format check
- **WHEN** a `/trust-revoke <openmrs-id>` command passes signature
  verification and channel restriction, but `<openmrs-id>` fails the
  `openmrs-id-validation` capability's format check
- **THEN** the system does not evaluate any rule, the same as if the
  command had been issued with no OpenMRS ID at all
