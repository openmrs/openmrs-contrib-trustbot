# OpenMRS Trust Bot — YAML Configuration Schema

> **Status:** Draft / In Progress  
> **Last updated:** 2026-09-08

Configuration is split across two files in the mounted `/config/` directory:

| File | Purpose |
|---|---|
| `config.yaml` | Service-level settings (non-secret operational config) |
| `rules.yaml` | Rules engine definitions (triggers and actions) |

**Secrets** (API keys, signing secrets, passwords) are never stored in YAML files. They are
injected via environment variables at runtime and referenced by name in `config.yaml` where
needed for documentation purposes only.

---

## `config.yaml`

```yaml
# =============================================================================
# OpenMRS Trust Bot — Service Configuration
# =============================================================================

# -----------------------------------------------------------------------------
# Discourse integration
# -----------------------------------------------------------------------------
discourse:
  base_url: "https://talk.openmrs.org"

  # Seconds a Discourse Workflow request's signed `timestamp` field may
  # differ from the service's current time (past or future) before it's
  # rejected as stale. Default 300 (5 minutes); not read by the native
  # webhook path, which has no equivalent field to check (Discourse
  # controls that payload/signature entirely).
  replay_window_seconds: 300

  # Minimum Discourse trust level a native user_promoted webhook event
  # must carry before a rule using it is evaluated. A native
  # user_promoted event fires on any trust-level increase, not only
  # reaching this threshold -- a promotion below it is silently ignored
  # (HTTP 200, no action), not an error. Default 1 -- the lowest trust
  # level attainable via promotion, so every genuine promotion passes
  # by default; raise this to require a higher trust level before a
  # rule using this trigger fires. Not read by the Workflow path,
  # whose own Discourse-side trigger condition already narrows which
  # promotions fire it.
  minimum_promotion_trust_level: 1

  # Discourse API credentials are supplied via environment variables:
  #   DISCOURSE_API_KEY
  #   DISCOURSE_API_USERNAME
  #
  # Webhook/Workflow signature verification secrets are supplied via:
  #   DISCOURSE_WEBHOOK_SECRET    (native Discourse webhooks)
  #   DISCOURSE_WORKFLOW_SECRET   (Discourse Workflow HTTP action steps)
  #
  # Which specific webhook event types or workflow names are acted on —
  # and what action each one triggers — is declared in rules.yaml
  # (type: webhook / type: workflow triggers), not here. Any name a rule
  # references is accepted; there is no single hardcoded name.

# -----------------------------------------------------------------------------
# Keycloak integration
# -----------------------------------------------------------------------------
keycloak:
  base_url: "https://id.openmrs.org"
  realm: "OpenMRS"

  retry:
    # Number of additional attempts after the first failure before giving up
    max_retries: 1
    # Seconds to wait between attempts
    retry_delay_seconds: 2

  # Keycloak service account credentials are supplied via environment variables:
  #   KEYCLOAK_CLIENT_ID
  #   KEYCLOAK_CLIENT_SECRET

# -----------------------------------------------------------------------------
# Slack integration
# -----------------------------------------------------------------------------
slack:
  # The private channel ID from which trust commands are accepted.
  # Commands issued from any other channel are rejected.
  trusted_channel_id: "C0123456789"

  # Default number of recent audit_log rows /trust-activity reports when
  # issued with no argument. Overridable per-invocation (e.g.
  # /trust-activity 20), capped at a hardcoded maximum of 50.
  default_log_length: 10

  # Slack app credentials are supplied via environment variables:
  #   SLACK_BOT_TOKEN
  #   SLACK_SIGNING_SECRET

# -----------------------------------------------------------------------------
# Rate limiting
# -----------------------------------------------------------------------------
rate_limiting:
  # Discourse webhook endpoint: max requests per window per source IP
  discourse_webhook:
    max_requests: 60
    window_seconds: 60

  # Slack commands: max commands per window per Slack user
  slack_commands:
    max_requests: 10
    window_seconds: 60

  # Admin log-level endpoint: max requests per window per source IP.
  # Generous by default since this is operator-only, far lower-volume
  # than the webhook/Slack surfaces above.
  admin_log_level:
    max_requests: 30
    window_seconds: 60

# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------
logging:
  # Application log level: DEBUG | INFO | WARNING | ERROR
  # Can also be set or overridden via LOG_LEVEL environment variable.
  # Can be changed at runtime via the admin API without restarting.
  level: "INFO"

  # Format for log output. 'json' recommended for production (Docker log
  # aggregation); 'text' may be easier for local development.
  format: "json"    # json | text

# -----------------------------------------------------------------------------
# Database
# -----------------------------------------------------------------------------
database:
  # Path inside the container to the SQLite audit database.
  # Should be within the host-mounted /data/ volume.
  path: "/data/audit.db"

# -----------------------------------------------------------------------------
# Admin API
# (Exposes health check and runtime log level control)
# -----------------------------------------------------------------------------
admin:
  # Port the FastAPI service listens on
  port: 8080

  # Whether to require authentication on admin endpoints.
  # Always set to true in production.
  require_auth: true

  # Whether to expose FastAPI's auto-generated /docs, /redoc, and
  # /openapi.json endpoints. Always false in production; set true (or
  # set the ENABLE_DOCS environment variable, which overrides this)
  # for local development convenience.
  enable_docs: false

  # Admin API credentials are supplied via environment variables:
  #   ADMIN_API_TOKEN

# -----------------------------------------------------------------------------
# Dry-run mode
# -----------------------------------------------------------------------------
# When true, every matched rule's actions are evaluated and logged to the
# audit log (status 'dry_run'), but no external system (e.g. Keycloak) is
# actually changed. Applies uniformly to the Discourse webhook and every
# Slack command. Can also be set or overridden via the DRY_RUN environment
# variable (true/false, case-insensitive); a blank/unset DRY_RUN falls back
# to this value.
dry_run: false
```

---

## `rules.yaml`

```yaml
# =============================================================================
# OpenMRS Trust Bot — Rules Configuration
# =============================================================================
#
# Rules are evaluated on every trigger event. Each rule specifies:
#   - One or more triggers (what causes this rule to fire)
#   - One or more actions (what happens when it fires)
#
# rules.yaml is re-read from disk on every trigger event, so rule changes
# take effect immediately without restarting the service.
# Note: config.yaml changes (URLs, rate limits, etc.) require a container restart.
#
# A rule fires when ANY of its listed triggers matches the incoming event
# (OR logic). AND logic (requiring multiple conditions to be true simultaneously)
# is not supported in the MVP but is noted as a future extension point.
# =============================================================================

rules:

  # ---------------------------------------------------------------------------
  # Automatically grant community edit access when a user reaches
  # Discourse Trust Level 2, via the "trusted" Discourse Workflow. Any
  # workflow name referenced here is accepted — there is no single
  # hardcoded name (see "Webhook and Workflow triggers" below).
  # ---------------------------------------------------------------------------
  - name: "Grant community edit access (Discourse TL2)"
    enabled: true
    triggers:
      - type: workflow
        name: "trusted"
    actions:
      - type: keycloak_add_groups
        groups:
          - jira-users
          - jira-trunk-developer
          - confluence-users
      # slack_notify: see "slack_notify action" below
      - type: slack_notify
        message: "${openmrs_id} trusted by OpenMRS Talk"

  # ---------------------------------------------------------------------------
  # Alternative: the same grant via Discourse's native `user_promoted`
  # webhook event instead of a Workflow.
  # ---------------------------------------------------------------------------
  # - name: "Grant community edit access (user_promoted webhook)"
  #   enabled: true
  #   triggers:
  #     - type: webhook
  #       name: "user_promoted"
  #   actions:
  #     - type: keycloak_add_groups
  #       groups:
  #         - jira-users
  #         - jira-trunk-developer
  #         - confluence-users

  # ---------------------------------------------------------------------------
  # Manually grant community edit access via Slack /trust command.
  # ---------------------------------------------------------------------------
  - name: "Grant community edit access (manual /trust)"
    enabled: true
    triggers:
      - type: slack_trust_command
    actions:
      - type: keycloak_add_groups
        groups:
          - jira-users
          - jira-trunk-developer
          - confluence-users

  # ---------------------------------------------------------------------------
  # Manually revoke community edit access via Slack /trust-revoke command.
  # ---------------------------------------------------------------------------
  - name: "Revoke community edit access (manual /trust-revoke)"
    enabled: true
    triggers:
      - type: slack_revoke_command
    actions:
      - type: keycloak_remove_groups
        groups:
          - jira-users
          - jira-trunk-developer
          - confluence-users
```

---

## Environment Variables Reference

All secrets and any settings that may differ between environments
(development, staging, production) are supplied via environment variables.
These are never stored in YAML files.

| Variable | Required | Description |
|---|---|---|
| `DISCOURSE_WORKFLOW_SECRET` | Yes | Shared secret used to verify every Discourse Workflow's HTTP action signature (`X-Discourse-Workflow-Signature`) — not scoped to one workflow name; which names are acted on is declared in `rules.yaml` |
| `DISCOURSE_WEBHOOK_SECRET` | Yes | Shared secret used to verify native Discourse webhook signatures (`X-Discourse-Event-Signature`) — which event types are acted on is declared in `rules.yaml` |
| `DISCOURSE_API_KEY` | Yes | Discourse API key for read access (used by `/trust-status`) |
| `DISCOURSE_API_USERNAME` | Yes | Discourse username associated with the API key |
| `KEYCLOAK_CLIENT_ID` | Yes | Client ID for the Trust Bot service account in Keycloak |
| `KEYCLOAK_CLIENT_SECRET` | Yes | Client secret for the Trust Bot service account |
| `SLACK_BOT_TOKEN` | Yes | Slack Bot OAuth token (`xoxb-...`) |
| `SLACK_SIGNING_SECRET` | Yes | Slack signing secret for request verification |
| `ADMIN_API_TOKEN` | Yes | Bearer token for the admin API endpoints |
| `LOG_LEVEL` | No | Overrides `logging.level` in `config.yaml` if set |
| `DRY_RUN` | No | Overrides `dry_run` in `config.yaml` if set (`true`/`false`, case-insensitive) |
| `ENABLE_DOCS` | No | Overrides `admin.enable_docs` in `config.yaml` if set (`true`/`false`, case-insensitive) — enables FastAPI's `/docs`, `/redoc`, and `/openapi.json`; local development only, never set in production |
| `CONFIG_PATH` | No | Path to `config.yaml`. Defaults to `/config/config.yaml` (the container mount path); `docker-compose.yml` always sets this explicitly to that same path, overriding `.env`, so this is only meaningful for local, non-Docker development |
| `RULES_PATH` | No | Path to `rules.yaml`. Defaults to `/config/rules.yaml` (the container mount path); `docker-compose.yml` always sets this explicitly to that same path, overriding `.env`, so this is only meaningful for local, non-Docker development |
| `DATABASE_PATH` | No | Overrides `database.path` in `config.yaml` if set. `docker-compose.yml` always sets this explicitly to the container mount path (`/data/audit.db`), overriding `.env`, so this is only meaningful for local, non-Docker development |

---

## Notes & Design Decisions

### Why two files?
Separating service config (`config.yaml`) from rules (`rules.yaml`) keeps
operational settings distinct from business logic. An ITSM member adding a
new rule only needs to edit `rules.yaml` and doesn't risk accidentally
changing a URL or rate limit.

### Hot-reload behavior
`rules.yaml` is re-read from disk on every trigger event. Rule changes
(adding, removing, enabling, disabling rules) take effect immediately without
restarting the service.

`config.yaml` is loaded once at startup. Changes to service-level settings
(URLs, rate limits, ports, etc.) require a container restart to take effect.
This is intentional — config changes are riskier and less frequent than rule
changes, and requiring a restart makes them a deliberate, visible operation.

### Trigger logic: OR vs. AND
In the MVP, multiple triggers within a rule use OR logic — the rule fires if
any trigger matches. This is sufficient for all current use cases. AND logic
(e.g. "Discourse TL2 AND at least one GitHub contribution") is a natural
future extension and should be accommodated in the schema by adding a
`match` field:

```yaml
# Future extension (not MVP):
triggers:
  match: all    # all | any (default: any)
  conditions:
    - type: workflow
      name: trusted
    - type: github_contribution
      min_commits: 1
```

### `enabled` flag
Each rule has an `enabled: true/false` flag, allowing a rule to be
temporarily disabled without deleting it — useful for testing or pausing
a rule during an incident.

### Webhook and Workflow triggers: matched by `type` + `name` only
`type: webhook` (a native Discourse webhook, identified by its
`X-Discourse-Event` header) and `type: workflow` (a Discourse
Workflow's HTTP action, identified by its `X-Discourse-Workflow` header)
both match purely on `name` equality — no payload-content matching.
There is no single hardcoded accepted name for either type; any name a
rule references is accepted. Payload/header *content* matching (e.g. a
future `condition` field evaluating something like
`"old_trust_level < 2 && new_trust_level >= 2"`) is explicitly deferred
— not needed today, since every configured trigger source already
fires only for the event this service should act on.

A `type: webhook` event name needs a parser registered in
`src/triggers/discourse_webhook.py` before it can be used (Discourse
defines that payload shape, not this project); an event name received
with no registered parser is acknowledged (HTTP 200) and ignored, not
treated as an error. A registered parser that cannot resolve a target
OpenMRS ID from the payload instead rejects with HTTP 400 — a real
error, logged, not a silent no-op. (Discourse's `user_badge_granted`/
`user_badge_revoked` webhook payloads currently carry only a numeric
user ID, never a username — there's an open Discourse Meta request to
add it; until then, a rule using either trigger will reject every
request with a clear "missing username" error rather than silently do
nothing, and will start working automatically once Discourse adds the
field.) A `type: workflow` payload needs top-level `username`,
`workflow`, and `timestamp` fields — the Workflow author controls the
rest of the shape. See "Workflow signing: workflow and timestamp
binding" below for why the latter two are required.

### Workflow signing: workflow and timestamp binding
A Discourse Workflow request's HMAC signature covers the entire raw
request body, but not the `X-Discourse-Workflow` header that selects
which rule fires — so without anything else, a captured, validly-signed
request could be resent under a *different* header value (since every
Workflow payload shares the same minimal shape) or replayed indefinitely.
Two fields inside the signed payload close this: `workflow` (must equal
the `X-Discourse-Workflow` header value — a mismatch is rejected with
HTTP 400) and `timestamp` (ISO 8601 — rejected with HTTP 400 if outside
`discourse.replay_window_seconds` of the service's current time, past
or future). Both are set by the Workflow's own Code step, before it
computes the signature, so they're covered by it like the rest of the
body — see README.md's "Set up a Discourse Workflow" section for the
exact Code step change needed.

This is deliberately scoped to the Workflow path only: native Discourse
webhooks compute their entire payload and signature on Discourse's own
servers, so this project has no way to add a signed field to them.

### `slack_notify` action: optional `channel`, templated `message`
`type: slack_notify` posts a message to Slack when a rule fires.
`message` is required and supports three placeholders: `${openmrs_id}`,
interpolated from the firing event's target OpenMRS ID — e.g.
`message: "${openmrs_id} trusted by OpenMRS Talk"`; `${discourse_base_url}`,
interpolated from `discourse.base_url`; and `${keycloak_base_url}`,
interpolated from `keycloak.base_url`. The latter two let a message
link to the subject's Discourse profile or Keycloak account using
Slack's `<url|label>` link syntax (not Markdown), e.g.
`message: "<${discourse_base_url}/u/${openmrs_id}|${openmrs_id}>
trusted by OpenMRS Talk"` or `message: "<${keycloak_base_url}|${openmrs_id}>
trusted by OpenMRS Talk"`. An unrecognized placeholder (a typo) fails
the action loudly rather than posting a broken message, consistent with
this project's "fail loudly" convention.

`channel` is optional and accepts either a Slack channel ID or a
`#name`; when omitted, it defaults to `config.yaml`'s
`slack.trusted_channel_id` (the same channel the slash commands are
restricted to). An explicit `channel` lets a rule post somewhere else,
e.g. `channel: "#community"` — but trustbot's bot user must already be
a member of that channel (`chat:write` alone isn't enough; see
README.md's Slack setup instructions), and inviting it into a
non-trusted channel for this purpose does not expand which channel is
authorized to issue slash commands — that remains governed solely by
`slack.trusted_channel_id`.

Unlike `keycloak_add_groups`/`keycloak_remove_groups`, `slack_notify`
has no `no_change` outcome: a notification has no prior state to
compare against, so its result is always `success`, `dry_run` (no
Slack API call made), or `failure`.

The posted message always disables Slack's automatic link unfurling
(`unfurl_links`/`unfurl_media`), so a `${discourse_base_url}`/
`${keycloak_base_url}` link never generates an unwanted preview card —
this applies to every message this service posts to Slack, not just
`slack_notify`'s.

### Sensitive data in YAML
YAML files are committed to version control. They must never contain secrets.
The environment variables table above defines all secret values; `config.yaml`
documents their names for reference but never their values.
