# Spec Delta

## MODIFIED Requirements

### Requirement: Adding groups is idempotent
The `keycloak_add_groups` action SHALL be safe to execute repeatedly with
the same input, producing no Keycloak-side change if the user already holds
the target groups. Membership SHALL be matched by each group's full path
(e.g. `/jira-users`), not by its leaf name alone, so a same-named group
nested elsewhere in the realm cannot be mistaken for the configured
top-level group.

#### Scenario: User already has all target groups
- **WHEN** the target OpenMRS ID is already a member of every group listed
  in the action
- **THEN** no group membership change is made in Keycloak and the action's
  result is reported as a no-op

#### Scenario: User has some but not all target groups
- **WHEN** the target OpenMRS ID is a member of only some of the listed
  groups
- **THEN** the action adds only the groups the user does not already have,
  and leaves existing memberships unchanged

#### Scenario: A same-named group exists elsewhere in the realm
- **WHEN** the realm contains a group sharing a leaf name with one of
  the action's configured groups, but at a different path (e.g.
  `/some-other-parent/jira-users` rather than the configured top-level
  `/jira-users`), and the target OpenMRS ID is a member of that
  differently-pathed group but not the configured one
- **THEN** the action still adds the user to the configured top-level
  group, rather than treating the differently-pathed membership as
  satisfying it
