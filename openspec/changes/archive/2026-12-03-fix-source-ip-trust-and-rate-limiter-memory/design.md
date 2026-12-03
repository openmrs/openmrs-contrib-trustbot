# Design

## Context

Confirmed by reading the code: `_source_ip()` (`src/api/webhooks.py`)
does `forwarded_for.split(",")[0].strip()`. README.md's "Operating
assumptions" section documents the expected single-reverse-proxy
deployment (nginx's `proxy_set_header X-Forwarded-For
$proxy_add_x_forwarded_for;`), which appends the real connecting peer's
address to whatever `X-Forwarded-For` value arrived with the request —
it does not replace it. A caller is free to send its own
`X-Forwarded-For` header value before ever reaching the proxy; nginx
appends after it, never validates or strips what's already there.

Confirmed `src/integrations/slack.py`'s `rate_limit_middleware` keys on
`body.get("user_id")` (a Slack user ID), not an IP — this fix is scoped
entirely to the Discourse webhook route.

Confirmed in `openspec/changes/archive/2026-10-01-add-rate-limiting/design.md`:
the unbounded-`_counters`-growth risk was already identified and
explicitly accepted, reasoning that the key space is naturally small at
this deployment's actual scale. That reasoning assumed every key is a
real, distinct caller. The `_source_ip()` bug this change fixes is
exactly a way to violate that assumption — an attacker can inject
arbitrarily many distinct *keys* without being arbitrarily many
distinct *callers*. Fixing the spoofing bug removes that specific
injection path, but pruning is implemented anyway as independent,
standalone hardening, since the original acceptance was conditional on
an assumption just shown to be fragile.

Confirmed `docker-compose.yml`'s `healthcheck.test` runs
`urllib.request.urlopen('http://localhost:8080/health', ...)` from
*inside* the container, hitting the container's own loopback interface
directly — never through the host's published port mapping. The
port-binding change below has no effect on it.

## Goals / Non-Goals

**Goals:**
- Make the Discourse webhook rate limiter's identity key reflect the
  real, trusted-proxy-confirmed source IP, not an attacker-suppliable
  value.
- Bound `RateLimiter`'s memory footprint to roughly "distinct keys seen
  within the current window," not "distinct keys ever seen."
- Make "the proxy is the only path in" (already an assumption this
  project states) actually true at the Docker level, not just asserted
  in README.md.

**Non-Goals:**
- A general, configurable "trust N proxy hops" mechanism (e.g. like
  `ProxyHeadersMiddleware`-style trusted-proxy-count config). This
  project has exactly one reverse proxy in its documented deployment
  model; hardcoding "take the last hop" is the correct, minimal fix for
  that specific topology, not a general-purpose proxy-chain feature
  nothing here currently needs.
- Changing the rate limiter's algorithm (still fixed-window) or adding
  a shared store (Redis, etc.) — out of scope, already explicitly
  decided against in `add-rate-limiting`'s design.md for this
  single-process deployment.
- A background pruning thread or scheduler. Prune-on-access, inside
  the lock already held for every `is_allowed()` call, is simpler and
  sufficient.

## Decisions

### Take the last hop, not a configurable depth
Rejected a more general "configure how many trusted hops to skip"
design in favor of simply reading `forwarded_for.split(",")[-1]`. This
project documents exactly one reverse proxy in front of the service
(README.md's "Operating assumptions"); a general mechanism would be
unused complexity. If a second proxy is ever introduced, this is a
one-line change to revisit, not a design this needs to anticipate now.

### Prune on access, not on a timer
`RateLimiter.is_allowed()` already takes `self._lock` for every call.
Iterating `_counters` once per call to drop entries whose window has
already closed, before the normal lookup/update, bounds the dict's size
to roughly the number of distinct keys seen within the current rolling
window — without a background thread, a scheduler, or any new
dependency. This is a direct, minimal extension of the module's
existing "simple, process-local, lock-guarded" design (its own
docstring's framing), not a new architecture.

### `127.0.0.1:8080:8080`, not a firewall rule
Binding the published port to localhost is a one-line, self-contained
fix that doesn't depend on the host's firewall being configured
correctly — unlike relying solely on an external firewall rule (which
could be absent, misconfigured, or disabled during maintenance), this
makes the container itself only reachable from the host where the
reverse proxy already runs, regardless of the host's other network
exposure.

## Risks / Trade-offs

- **"Last hop" is still not a universal trusted-proxy solution** — a
  deployment with more than one proxy in the chain (not this project's
  documented model) would need a different, depth-aware mechanism. →
  Accepted: matches this project's actual, documented deployment
  exactly; revisit only if that topology changes.
- **Pruning adds a full dict scan to every `is_allowed()` call** → At
  this deployment's scale (one Discourse instance, one Slack
  workspace's members), the key space is small enough that this is
  negligible; if it ever weren't, that would itself indicate the
  identity-spoofing bug had reappeared elsewhere, which is the more
  urgent problem.
- **The port-binding fix only helps when the proxy runs on the same
  host as the container** — a deployment where the proxy is a separate
  host entirely would need `0.0.0.0` (or a specific non-loopback
  interface) and must rely on a network-level firewall instead. →
  Out of scope here since it doesn't match this project's documented
  single-host deployment; noted in the updated README.md language.

## Migration Plan

Purely additive/corrective — no config or data migration. Existing
callers within their configured limits are unaffected. The only
observable behavior change is to which `X-Forwarded-For` value is used
as the rate-limit key, which only matters for a caller sending a
multi-value header (the legitimate single-proxy case already produces
a single value most of the time — nginx only prepends to an existing
value if the incoming request already had one, which a normal Discourse
webhook delivery doesn't). Deploy in any order relative to other
batches; no coordination needed with infrastructure outside this repo
beyond the docker-compose port-binding change taking effect on next
`docker compose up`.
