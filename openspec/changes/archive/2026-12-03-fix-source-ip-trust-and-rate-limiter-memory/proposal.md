# Proposal

## Why

A security review, independently verified, found that
`src/api/webhooks.py`'s `_source_ip()` trusts the *first*
comma-separated value in `X-Forwarded-For`. README.md's own documented
deployment assumption is a single reverse proxy (nginx) using
`proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;` — which
*appends* the real connecting client's IP to whatever value was already
present in the incoming request. So an attacker sending their own
`X-Forwarded-For: <spoofed-value>` header through the proxy ends up
with nginx producing `X-Forwarded-For: <spoofed-value>,
<attacker-real-ip>` — and today's code reads the attacker-controlled
first value, not the one nginx itself appended. README.md already
documents a narrower version of this risk (a caller evading *their own*
rate limit); the sharper variant — spoofing *Discourse's own* apparent
IP to exhaust *Discourse's* shared bucket, getting real
Discourse-originated requests (including revokes) 429'd — is not
currently documented and is this fix's actual motivation.

This also reopens a risk this project already explicitly accepted once:
`add-rate-limiting`'s archived design.md noted the rate limiter's
`_counters` dict is never pruned, accepting it as "not a real concern
at this deployment's actual scale (one Discourse instance's requests,
one Slack workspace's members)" — a key-space-is-naturally-small
assumption that a spoofable identity key directly undermines (an
attacker can inject arbitrarily many fake "source IPs" into that key
space). Fixing the identity-spoofing bug closes the *injection* path,
but pruning is still worth doing as independent, standalone hardening
rather than re-relying on an assumption that was already shown to be
fragile.

Finally, `docker-compose.yml` publishes port 8080 on all host
interfaces, not just localhost — undermining the "the proxy should be
the only path in" premise the above fixes (and README.md's own stated
assumption) depend on.

## What Changes

- `src/api/webhooks.py`'s `_source_ip()`: use the *last*
  comma-separated `X-Forwarded-For` value (the hop the trusted proxy
  itself appended) instead of the first (attacker-supplied). Scoped to
  this project's documented single-reverse-proxy deployment, not a
  general configurable trusted-proxy-depth mechanism. Only the
  Discourse webhook route is affected — the Slack command rate limiter
  is keyed by Slack `user_id`, not IP, and is untouched.
- `src/ratelimit.py`'s `RateLimiter.is_allowed()`: prune counter
  entries whose window has already closed, opportunistically on each
  call, inside the existing lock. No background thread, scheduler, or
  new dependency — a simple prune-on-access, consistent with this
  module's existing "simple, process-local, lock-guarded" design.
- `docker-compose.yml`: bind the published port to
  `127.0.0.1:8080:8080` instead of `8080:8080`, so it's reachable only
  from the host itself.
- `README.md`'s "Operating assumptions" bullet updated to describe
  both the fix and the residual risk that remains (direct-proxy-bypass,
  now narrowed by the port-binding change, not eliminated — a
  firewall/network-topology responsibility outside this repo).

## Capabilities

### Modified Capabilities
- `discourse-webhook-rate-limiting`: "Requests are rate limited per
  source IP" gains a scenario clarifying exactly how the source IP is
  derived from `X-Forwarded-For` (last hop, not first), since the spec
  was previously silent on this and that silence is exactly where the
  vulnerability lived.

## Impact

- `src/api/webhooks.py`: one-line change to `_source_ip()`.
- `src/ratelimit.py`: `is_allowed()` gains a pruning step; no change to
  its public behavior or signature.
- `docker-compose.yml`: port binding changed; `healthcheck` is
  unaffected (it curls `http://localhost:8080/health` from inside the
  container's own network namespace, never through the published port
  mapping).
- `README.md`: one bullet updated.
- `tests/unit/api/test_webhooks.py`: the existing
  `test_rate_limit_keyed_by_first_x_forwarded_for_address` test
  asserts today's (incorrect) first-hop behavior by name and by
  assertion — it's rewritten for last-hop semantics, including a
  scenario proving a spoofed *leading* hop can no longer evade/corrupt
  the rate limit's identity key.
- `tests/unit/test_ratelimit.py`: new tests for the pruning behavior.
