# Tasks

## 1. Trust the last X-Forwarded-For hop, not the first

- [x] 1.1 In `src/api/webhooks.py`'s `_source_ip()`, change
      `forwarded_for.split(",")[0].strip()` to
      `forwarded_for.split(",")[-1].strip()`, and update its docstring
      accordingly. Verify by running the existing
      `test_rate_limit_keyed_by_first_x_forwarded_for_address` test and
      confirming it now fails (it asserts the old, first-hop behavior by
      name) — this confirms the change took effect before task 1.2 fixes
      the test itself.
- [x] 1.2 Rewrite `tests/unit/api/test_webhooks.py`'s
      `test_rate_limit_keyed_by_first_x_forwarded_for_address` as
      `test_rate_limit_keyed_by_last_x_forwarded_for_address`, asserting
      last-hop semantics: two requests with the same last value but
      different leading values share a rate-limit counter; a request
      with a different last value gets its own counter. Add a second
      test, `test_spoofed_leading_hop_does_not_evade_rate_limit`,
      specifically asserting that varying only the leading
      (caller-supplied) value across repeated requests does not reset
      or create a new counter — the direct regression test for the
      vulnerability. Verify both tests pass.

## 2. Prune expired rate-limiter entries

- [x] 2.1 In `src/ratelimit.py`'s `RateLimiter.is_allowed()`, before the
      existing lookup/update for the current call's key, remove every
      entry from `self._counters` whose window has already closed
      (`now - window_start >= self._window_seconds`), inside the
      already-held lock. Verify with a unit test in
      `tests/unit/test_ratelimit.py` asserting that after enough time
      passes for a key's window to close, and a request for a
      *different* key occurs, the expired key is no longer present in
      `limiter._counters` (inspecting the internal dict directly, since
      pruning has no externally-observable effect on `is_allowed()`'s
      return value — only on memory footprint).
- [x] 2.2 Verify (no code change expected) that the existing
      `test_concurrent_calls_never_allow_more_than_max_requests` test
      still passes unchanged — pruning must not introduce a race or
      double-count under concurrent access, since it runs inside the
      same lock as the rest of the method.

## 3. Bind the published port to localhost

- [x] 3.1 In `docker-compose.yml`, change `ports: ["8080:8080"]` to
      `ports: ["127.0.0.1:8080:8080"]`. Verify by reading the file back
      and confirming the `healthcheck` section (which hits
      `http://localhost:8080/health` from inside the container) is
      untouched and unaffected, consistent with design.md's reasoning
      that it never goes through the published port mapping.

## 4. Documentation

- [x] 4.1 Update README.md's "Operating assumptions" bullet on
      `X-Forwarded-For` to describe the fix (last hop, not first) and
      the narrowed residual risk: a caller reaching the service
      directly, bypassing the proxy entirely, can still set an
      arbitrary `X-Forwarded-For` value with no proxy to append a real
      one after it — this remains a network-topology/firewall
      responsibility, now also narrowed by task 3.1's port-binding
      change rather than left to documentation alone.

## 5. Full-suite verification

- [x] 5.1 Run the full test suite (`pytest`) and confirm it passes,
      including every test updated or added above and the rest of the
      suite (Slack command rate limiting, which is keyed by user_id and
      untouched by this change) unaffected.

## Workflow follow-up

- [x] Confirmed production's nginx topology via
  `openmrs/openmrs-contrib-itsmresources`'s
  `ansible/host_vars/goba.openmrs.org/vars`: nginx runs on the same
  host and proxies `trustbot.openmrs.org` via `proxy_pass
  http://127.0.0.1:8086;` — host-level nginx reaching the container
  over loopback, exactly matching this change's assumption. The
  port-binding fix is safe to deploy as-is.
- Production's actual deployment docker-compose.yml lives in a separate
  repo, `openmrs/openmrs-contrib-ansible-docker-compose`
  (`files/trustbot/docker-compose.yml`), not a host-local override as
  first assumed. Confirmed it has the exact same unbound-port gap:
  `ports: ["8086:8080"]`, publishing on all host interfaces. This
  repo's `docker-compose.yml` fix does not, and cannot, touch that
  separate repo. The user will apply the equivalent fix
  (`"127.0.0.1:8086:8080"`) there directly, outside this change.
- Archive this change once implementation and the above are confirmed,
  then continue to Batch D (audit integrity + Keycloak group-matching
  correctness) per the approved plan at
  /Users/bmamlin/.claude/plans/squishy-soaring-thimble.md.
