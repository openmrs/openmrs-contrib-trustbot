# Spec Delta

## MODIFIED Requirements

### Requirement: A matched rule can post a templated Slack message
A rule's actions list SHALL support a `slack_notify` action that posts a
message to Slack, with `${openmrs_id}` in its configured `message`
template interpolated from the firing event's target OpenMRS ID,
`${discourse_base_url}` interpolated from `config.yaml`'s
`discourse.base_url`, and `${keycloak_base_url}` interpolated from
`config.yaml`'s `keycloak.base_url`.

#### Scenario: A Discourse-triggered grant posts a notification
- **WHEN** a matched rule's actions include `slack_notify` with
  `message: "${openmrs_id} trusted by OpenMRS Talk"` and the rule fires
  for OpenMRS ID `jdoe`
- **THEN** the system posts "jdoe trusted by OpenMRS Talk" to Slack

#### Scenario: A message links to the user's Discourse profile
- **WHEN** a matched rule's actions include `slack_notify` with
  `message: "<${discourse_base_url}/u/${openmrs_id}|${openmrs_id}>
  trusted by OpenMRS Talk"`, `discourse.base_url` is configured as
  `https://talk.openmrs.org`, and the rule fires for OpenMRS ID `jdoe`
- **THEN** the system posts
  `<https://talk.openmrs.org/u/jdoe|jdoe> trusted by OpenMRS Talk` to
  Slack

#### Scenario: A message links to the user's Keycloak account
- **WHEN** a matched rule's actions include `slack_notify` with
  `message: "<${keycloak_base_url}|${openmrs_id}> trusted by OpenMRS
  Talk"`, `keycloak.base_url` is configured as
  `https://id.openmrs.org`, and the rule fires for OpenMRS ID `jdoe`
- **THEN** the system posts
  `<https://id.openmrs.org|jdoe> trusted by OpenMRS Talk` to Slack
