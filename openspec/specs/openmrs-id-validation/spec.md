# openmrs-id-validation Specification

## Purpose

Defines the format an OpenMRS ID must satisfy to be accepted at any
point it enters the rules engine or a read-only lookup, and what
happens when it doesn't — a single shared contract the per-command and
per-trigger capabilities reference, rather than each defining its own.

## Requirements

### Requirement: An OpenMRS ID must match a strict allow-list
An OpenMRS ID SHALL be accepted only if, after stripping leading and
trailing whitespace, it is 1 to 64 characters long and contains only
ASCII letters, digits, `.`, `_`, and `-`. Any other value — including
blank, too long, or containing any other character — SHALL be rejected
before reaching Keycloak, Discourse, the rules engine, or the audit
log.

#### Scenario: A valid OpenMRS ID
- **WHEN** an OpenMRS ID consists only of ASCII letters, digits, `.`,
  `_`, or `-`, and is 1 to 64 characters after stripping whitespace
- **THEN** it is accepted

#### Scenario: A blank OpenMRS ID
- **WHEN** an OpenMRS ID is empty, or consists only of whitespace
- **THEN** it is rejected

#### Scenario: An OpenMRS ID containing a disallowed character
- **WHEN** an OpenMRS ID contains any character outside ASCII letters,
  digits, `.`, `_`, and `-` — including `/`, `<`, `>`, `@`, `|`, or a
  backtick
- **THEN** it is rejected, regardless of where in the string that
  character appears

#### Scenario: An OpenMRS ID longer than 64 characters
- **WHEN** an OpenMRS ID is longer than 64 characters after stripping
  whitespace
- **THEN** it is rejected

### Requirement: An accepted OpenMRS ID is normalized to lowercase
An OpenMRS ID that passes the allow-list check SHALL be converted to
lowercase before being used anywhere — a Keycloak or Discourse lookup,
rule evaluation, an audit log row, or a Slack message — so that the
same target is represented consistently regardless of the case it was
originally entered in.

#### Scenario: A mixed-case OpenMRS ID is accepted
- **WHEN** an accepted OpenMRS ID contains uppercase letters (e.g.
  `ALICE`)
- **THEN** it is normalized to lowercase (`alice`) before being used
  anywhere downstream

### Requirement: Rejecting disallowed characters closes markup injection as a side effect
The allow-list SHALL exclude every character Slack's message markup
syntax requires (`<`, `>`, `@`, `|`, backtick), so an OpenMRS ID that
would have let someone inject Slack markup (e.g. an `@everyone`
mention or a disguised link) into a channel message or the
`/trust-activity` feed SHALL be rejected by the same check, with no
separate markup-specific escaping needed.

#### Scenario: An OpenMRS ID containing Slack markup syntax
- **WHEN** an OpenMRS ID contains any of `<`, `>`, `@`, `|`, or a
  backtick, attempting to inject Slack markup into a message that
  echoes it
- **THEN** it is rejected by the same allow-list check, before any
  message containing it is ever composed
