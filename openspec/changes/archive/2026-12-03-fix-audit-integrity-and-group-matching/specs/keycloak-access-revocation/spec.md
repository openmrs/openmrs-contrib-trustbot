# Spec Delta

## MODIFIED Requirements

### Requirement: Removing groups is idempotent
The `keycloak_remove_groups` action SHALL be safe to execute repeatedly
with the same input, producing no Keycloak-side change if the user
already lacks all of the target groups. Membership SHALL be matched by
each group's full path (e.g. `/jira-users`), not by its leaf name
alone, so a same-named group nested elsewhere in the realm cannot be
mistaken for the configured top-level group.

#### Scenario: User already lacks all target groups
- **WHEN** the target OpenMRS ID is not a member of any group listed in
  the action
- **THEN** no group membership change is made in Keycloak and the
  action's result is reported as a no-op

#### Scenario: User has some but not all target groups
- **WHEN** the target OpenMRS ID is a member of only some of the listed
  groups
- **THEN** the action removes only the groups the user currently has, and
  leaves the rest of their membership state unchanged

#### Scenario: A same-named group exists elsewhere in the realm
- **WHEN** the realm contains a group sharing a leaf name with one of
  the action's configured groups, but at a different path, and the
  target OpenMRS ID is a member of that differently-pathed group but
  not the configured top-level one
- **THEN** the action reports that group as not removed (the user
  never held the configured top-level membership), rather than
  falsely reporting it as removed because a differently-pathed group
  shares its name
