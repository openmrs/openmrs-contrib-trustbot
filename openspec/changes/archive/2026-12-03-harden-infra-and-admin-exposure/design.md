# Design

## Context

See proposal.md for motivation. Five independent hardening items,
bundled as the final batch of the security remediation plan. Confirmed
by reading the current repo state (not the original review's
line numbers, which may have drifted):

- `Dockerfile` has no `USER` directive (runs as root) and pins `FROM
  python:3.12-slim` by floating tag.
- `src/api/admin.py`'s `POST /admin/log-level` has no rate limiting,
  unlike `POST /webhook/discourse` (`src/api/webhooks.py`, via
  `src/ratelimit.py: RateLimiter`, keyed by source IP) and all four
  Slack commands (keyed by Slack user ID).
- `src/main.py`'s `FastAPI(title="OpenMRS Trust Bot")` call sets none
  of `docs_url`/`redoc_url`/`openapi_url`, so `/docs`, `/redoc`, and
  `/openapi.json` are all reachable unconditionally.
- `.github/workflows/docker.yml` pins every third-party action
  (`actions/checkout@v7`, `actions/setup-python@v7`,
  `docker/setup-qemu-action@v4`, `docker/setup-buildx-action@v4`,
  `docker/metadata-action@v6`, `docker/login-action@v4`,
  `docker/build-push-action@v7`) by a floating version tag.
- `requirements-dev.txt` has `httpx2==2.13.1` with no corresponding
  `import httpx2` anywhere in the repo (confirmed via grep) — a
  legitimate but unused pre-release package (verified earlier in this
  project's history via `pip show`, not a typosquat).

## Goals / Non-Goals

**Goals:**
- Reduce the container's and CI pipeline's attack surface and blast
  radius without changing any user-facing behavior of the four
  existing externally-reachable surfaces (Slack commands, Discourse
  webhook, health check, log-level change).
- Make `/admin/log-level` consistent with this project's existing
  rate-limiting pattern rather than introducing a new one.
- Keep `/docs`/`/redoc`/`/openapi.json` available for local
  development without a code change — an env/config flag, not a
  hardcoded removal.

**Non-Goals:**
- Dependency-hash pinning (`pip-compile --generate-hashes` or
  similar) — noted as a follow-up in tasks.md, not implemented here;
  larger effort, lower marginal value at this project's size, per the
  approved plan.
- Any change to `/health`, `/webhook/discourse`, or the Slack command
  surfaces — already rate-limited and audited; out of scope.
- A general secrets-scanning or SBOM pipeline — not part of the
  original review's findings for this batch.

## Decisions

### Admin rate limiting reuses the existing `RateLimiter`, keyed by source IP
`src/ratelimit.py`'s `RateLimiter` is already process-shared
infrastructure (one instance per protected surface, constructed once in
`src/main.py`). `/admin/log-level` gets its own `RateLimiter` instance
(a new `rate_limiting.admin_log_level` config sub-section, mirroring
`discourse_webhook`/`slack_commands`), keyed by source IP via the same
last-hop `X-Forwarded-For` derivation already used by
`src/api/webhooks.py: _source_ip()` — extracted to a small shared
helper (`src/ratelimit.py` or a new `src/source_ip.py`) rather than
duplicated, since the admin endpoint sits behind the same reverse proxy
assumption documented in README.md. A separate instance (not sharing
the webhook's) because the admin endpoint has a distinct, operator-only
call pattern — bursts of Slack/Discourse traffic shouldn't be able to
exhaust an operator's ability to change the log level, and vice versa.

### `/docs` gating via a config+env flag, mirroring `dry_run`/`DRY_RUN`
A new `admin.enable_docs: bool = False` config field, overridable via
an `ENABLE_DOCS` environment variable — the exact same
config-value-with-env-override pattern `dry_run`/`DRY_RUN` already
establishes in `src/main.py`, so there's one pattern to learn rather
than two. When disabled, `FastAPI(docs_url=None, redoc_url=None,
openapi_url=None, ...)` is constructed instead of the default, which
makes all three endpoints 404 (FastAPI's own behavior when these are
`None`) rather than requiring separate route-removal logic.

### Base image pinned by digest, with the tag kept in a comment
`FROM python:3.12-slim@sha256:<digest>` with a `# python:3.12-slim as
of <date>` comment above it, so a future bump is a one-line, documented
change (re-resolve the tag's current digest, update the comment's
date) rather than a mystery hash with no provenance.

### GitHub Actions pinned by commit SHA, tag kept in a trailing comment
Each `uses:` line becomes `uses: <action>@<40-char-sha> # <original
tag>`, resolved from each action's current tag via `git ls-remote
--tags`, confirming the tag is a direct (non-annotated) ref so the
resolved SHA is the actual commit rather than a tag object.

## Risks / Trade-offs

- **Pinning the base image/actions by digest means security patches
  require a manual bump** → acceptable at this project's scale and
  release cadence (confirmed low-frequency Docker releases, triggered
  manually per the existing `docker.yml` workflow); a drive-by
  Dependabot/renovate config to automate the bump is a reasonable
  follow-up, not blocking this batch.
- **A dedicated `RateLimiter` for `/admin/log-level` means an operator
  issuing many legitimate log-level changes in quick succession (e.g.
  during an incident) could hit the limit** → mitigated by setting a
  generous default (the admin endpoint is operator-only, far
  lower-volume than the webhook/Slack surfaces) in
  `config/config.example.yaml`, documented as tunable.
- **Disabling `/docs` by default is a behavior change for anyone
  currently relying on it in a non-local deployment** → acceptable per
  the proposal; the README's Setup instructions already assume local
  development reads `.env`, so adding `ENABLE_DOCS=true` there is a
  one-line addition to the existing local-dev setup, not a new
  mechanism.

## Migration Plan

1. Deploy this change's code and config changes together — the new
   `rate_limiting.admin_log_level` config key is required (no default
   in `ServiceConfig`, matching the existing `discourse_webhook`/
   `slack_commands` sub-configs), so `config/config.yaml` must be
   updated alongside the code, or startup fails fast via Pydantic
   validation (the same behavior already established for the other
   two rate-limit sub-configs).
2. `admin.enable_docs` defaults to `False` when omitted entirely, so
   no config change is required for that part to take effect safely.
3. The Dockerfile/CI/dependency changes take effect on the next image
   build; no runtime migration needed.

Rollback: reverting the code is safe. The new config key becomes
unused (ignored) rather than required if the code is rolled back first
without rolling back `config.yaml`; rolling back `config.yaml` without
the code would fail `ServiceConfig` validation at startup (same
behavior other required rate-limit sub-configs already have), so roll
back code and config together.
