# admin-log-level-rate-limiting Specification

## Purpose

Protects `POST /admin/log-level` from being flooded with requests, by
rejecting excess requests per source IP and logging each violation —
mirroring the rate limiting already applied to this service's other
externally-reachable endpoints.

## Requirements

### Requirement: Requests are rate limited per source IP
The system SHALL track incoming `POST /admin/log-level` requests per
source IP address and enforce the configured limit
(`rate_limiting.admin_log_level.max_requests` per
`rate_limiting.admin_log_level.window_seconds`), using the same
last-hop `X-Forwarded-For` derivation already used for
`POST /webhook/discourse`.

#### Scenario: Requests within the limit
- **WHEN** a source IP has made fewer requests than the configured
  maximum within the current window
- **THEN** the request proceeds to authorization and the rest of the
  existing processing

### Requirement: Exceeding the limit is rejected before authorization
A request from a source IP that has exceeded the configured limit
SHALL be rejected with an HTTP 429 response before the bearer-token
authorization check or any log-level change.

#### Scenario: Source IP exceeds the configured limit
- **WHEN** a source IP has already made `max_requests` requests within
  the current `window_seconds` window
- **THEN** the service responds with HTTP 429 and takes no further
  action — the bearer token is not checked and the log level is not
  changed

### Requirement: Violations are logged
Every rejected-for-rate-limit request SHALL be logged at WARNING level
or above, identifying the source IP.

#### Scenario: A request is rejected for exceeding the rate limit
- **WHEN** the service responds with HTTP 429 for exceeding the rate
  limit
- **THEN** a WARNING-level (or higher) log entry is emitted
  identifying the source IP that was rate limited
