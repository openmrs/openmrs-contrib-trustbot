# Proposal

## Why

This is Batch E (the last) of the security review remediation effort
(Batches A-D already implemented and archived). Five confirmed,
straightforward hardening gaps remain: the container runs as root with
a floating base-image tag, `/admin/log-level` has no rate limit (every
other externally-reachable endpoint already does), FastAPI's
auto-generated `/docs`/`/redoc`/`/openapi.json` are exposed
unconditionally, GitHub Actions are pinned by mutable tag rather than
commit SHA, and `requirements-dev.txt` carries an unused dependency.
None of these are currently exploitable bypasses on their own, but each
widens the attack surface or blast radius of a future compromise for no
functional benefit.

## What Changes

- `Dockerfile`: add a non-root `USER`; pin the base image by digest
  instead of a floating tag.
- `src/api/admin.py`: rate-limit `POST /admin/log-level` using the
  existing `RateLimiter`, keyed by source IP — the same mechanism
  already protecting `POST /webhook/discourse`.
- `src/main.py`: gate FastAPI's `/docs`, `/redoc`, and `/openapi.json`
  behind a config/env flag, off by default, so they're disabled unless
  explicitly enabled for local development.
- `.github/workflows/docker.yml`: pin third-party actions by commit SHA
  instead of a floating version tag.
- `requirements-dev.txt`: remove the unused `httpx2==2.13.1`; add
  `httpx` explicitly as a direct dev dependency (needed for FastAPI's
  `TestClient`, currently only present transitively via
  `python-keycloak`).

## Capabilities

### New Capabilities
- `admin-log-level-rate-limiting`: rate limiting `POST
  /admin/log-level` per source IP, mirroring the existing
  `discourse-webhook-rate-limiting` / `slack-command-rate-limiting`
  capabilities for this project's other externally-reachable endpoints.
- `api-docs-exposure`: whether FastAPI's auto-generated `/docs`,
  `/redoc`, and `/openapi.json` endpoints are reachable, controlled by
  a config/env flag that defaults to disabled.

### Modified Capabilities
(none — the Docker/CI/dependency changes are build- and
deployment-time hardening with no corresponding externally observable
request/response behavior change, so they carry no spec delta)

## Impact

- `Dockerfile`, `.github/workflows/docker.yml`, `requirements-dev.txt`
  — build/deploy-time only, no spec-level behavior change.
- `src/api/admin.py`, `src/main.py` — new externally observable
  behavior (HTTP 429 on excess `/admin/log-level` requests; `/docs` /
  `/redoc` / `/openapi.json` return 404 unless explicitly enabled).
- `src/config.py`, `config/config.example.yaml`,
  `openspec/specs/config-schema.md` — two new config fields:
  `rate_limiting.admin_log_level` (mirrors the existing
  `discourse_webhook`/`slack_commands` sub-configs) and
  `admin.enable_docs` (mirrors the existing `dry_run` config+env-override
  pattern, via a new `ENABLE_DOCS` environment variable).
