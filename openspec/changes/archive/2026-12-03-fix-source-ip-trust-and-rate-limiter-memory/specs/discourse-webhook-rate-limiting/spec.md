# Spec Delta

## MODIFIED Requirements

### Requirement: Requests are rate limited per source IP
The system SHALL track incoming `POST /webhook/discourse` requests per
source IP address and enforce the configured limit
(`rate_limiting.discourse_webhook.max_requests` per
`rate_limiting.discourse_webhook.window_seconds`). When an
`X-Forwarded-For` header is present, the source IP SHALL be the *last*
comma-separated value in it — the hop the deployment's own trusted
reverse proxy appends — not the first, which a caller could set to an
arbitrary value.

#### Scenario: Requests within the limit
- **WHEN** a source IP has made fewer requests than the configured
  maximum within the current window
- **THEN** the request proceeds to signature verification and the rest
  of the existing processing pipeline

#### Scenario: Source IP is derived from the last X-Forwarded-For hop
- **WHEN** an incoming request's `X-Forwarded-For` header contains
  multiple comma-separated values
- **THEN** the system uses the last value as the source IP for
  rate-limiting purposes, regardless of what a caller prepended before
  it

## ADDED Requirements

### Requirement: A spoofed leading hop cannot evade or corrupt the rate limit
A caller that sends its own `X-Forwarded-For` header value before
reaching the trusted reverse proxy SHALL NOT be able to use that value
to obtain a fresh rate-limit counter, or to attribute its requests to a
different apparent source IP, since only the last (proxy-appended) hop
is used as the key.

#### Scenario: Varying a spoofed leading hop does not reset the limit
- **WHEN** a caller sends repeated requests whose `X-Forwarded-For`
  header has a different, caller-supplied leading value each time but
  the same trailing (proxy-appended) value
- **THEN** all of those requests are counted against the same
  rate-limit key, and the limit is enforced across them as if the
  leading value were absent
