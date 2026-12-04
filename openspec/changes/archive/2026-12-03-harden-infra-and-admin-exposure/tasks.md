# Tasks

## 1. Rate limit `/admin/log-level`

- [x] 1.1 Add a `rate_limiting.admin_log_level: RateLimitRule` field to
      `RateLimitingConfig` (`src/config.py`), required like the
      existing `discourse_webhook`/`slack_commands` sub-configs.
      Document it in `config/config.example.yaml` and
      `openspec/specs/config-schema.md` alongside the other two.
      Verify with a unit test confirming `ServiceConfig` validation
      fails when `rate_limiting.admin_log_level` is omitted.
- [x] 1.2 Extract `src/api/webhooks.py`'s `_source_ip()` into a shared
      helper (e.g. `src/source_ip.py: source_ip(request)`), used by
      both `src/api/webhooks.py` and the new admin rate-limit check
      below — same last-hop `X-Forwarded-For` derivation, no behavior
      change for the webhook route. Verify the existing
      `tests/unit/api/test_webhooks.py` source-IP tests still pass
      unchanged against the extracted helper.
- [x] 1.3 Add a `rate_limiter: RateLimiter` parameter to
      `create_admin_router()` (`src/api/admin.py`). In
      `set_log_level()`, check `rate_limiter.is_allowed(source_ip(request))`
      before the authorization check; on failure, log a WARNING
      identifying the source IP and return HTTP 429 without checking
      the bearer token or changing the log level. Verify with new
      unit tests in `tests/unit/api/test_admin.py` (update
      `make_client()` to accept and pass a `RateLimiter`): requests
      within the limit proceed to the existing auth/validation checks
      unchanged; a request exceeding the limit gets HTTP 429 with no
      log-level change and no auth check (assert the bearer token is
      never validated, e.g. by checking a wrong-token request within
      the limit is 401 but the same sequence after the limit is
      exhausted is 429); the rejection is logged at WARNING with the
      source IP.
- [x] 1.4 Wire a new `admin_log_level_rate_limiter = RateLimiter(...)`
      into `src/main.py` using `config.rate_limiting.admin_log_level`,
      and pass it to `admin.create_admin_router(...)`. Add
      `rate_limiting.admin_log_level` to every test fixture's
      `CONFIG_YAML` that currently constructs a `ServiceConfig` for the
      real app (`tests/security/test_admin_log_level.py`,
      `test_discourse_webhook.py`, `test_dry_run_mode.py`,
      `test_rate_limiting.py`, `test_slack_revoke_command.py`,
      `test_slack_trust_command.py`, `test_slack_trust_status_command.py`,
      `tests/unit/test_access_log.py`, `tests/unit/test_main.py` —
      confirmed via grep as every file with a `rate_limiting:` fixture
      block). Add a new test to `tests/security/test_rate_limiting.py`
      exercising `/admin/log-level` through the real app, mirroring its
      existing discourse-webhook/Slack rate-limit tests. Verify the
      full suite passes with no other fixture needing changes.

## 2. Gate FastAPI's auto-generated docs

- [x] 2.1 Add `enable_docs: bool = False` to `AdminConfig`
      (`src/config.py`). Document it in `config/config.example.yaml`
      and `openspec/specs/config-schema.md`, following the exact
      `dry_run`/`DRY_RUN` config+env-override pattern. Verify with a
      unit test confirming `AdminConfig()` defaults `enable_docs` to
      `False` when omitted from `config.yaml`.
- [x] 2.2 In `src/main.py`, read an `ENABLE_DOCS` environment variable
      the same way `DRY_RUN` is read (falling back to
      `config.admin.enable_docs` when unset/blank), and construct
      `FastAPI(title="OpenMRS Trust Bot", docs_url=... , redoc_url=...,
      openapi_url=...)` — `None` for all three when docs are disabled,
      the FastAPI defaults (`"/docs"`, `"/redoc"`, `"/openapi.json"`)
      when enabled. Verify with new tests in `tests/unit/test_main.py`
      (or a new `tests/security/test_api_docs_exposure.py` mirroring
      `test_admin_log_level.py`'s real-app pattern): `GET /docs`,
      `/redoc`, `/openapi.json` all 404 by default; all three succeed
      with `admin.enable_docs: true` in config; all three succeed with
      `ENABLE_DOCS=true` overriding a `false` config value; all three
      stay disabled with `ENABLE_DOCS=false` overriding a `true` config
      value.
- [x] 2.3 Add `ENABLE_DOCS` to `.env.example` with a short comment
      (mirrors the existing `DRY_RUN` entry), noting it's for local
      development only.

## 3. Container hardening

- [x] 3.1 Add a non-root `USER` to `Dockerfile` (create a dedicated
      unprivileged user/group, `chown` the `/app` directory to it
      before switching). Verify by building the image and running
      `docker run --rm <image> id` (or an equivalent in a committed
      CI step/local note), confirming the resulting UID/GID is not 0.
- [x] 3.2 Pin `Dockerfile`'s `FROM python:3.12-slim` by digest
      (`FROM python:3.12-slim@sha256:<digest>`), with a comment noting
      the tag it corresponds to and the date resolved, and how to
      refresh it (`docker pull python:3.12-slim && docker inspect
      --format '{{index .RepoDigests 0}}' python:3.12-slim`). Verify
      the image still builds successfully with `docker compose build`.

## 4. CI hardening

- [x] 4.1 Pin every third-party `uses:` step in
      `.github/workflows/docker.yml` by commit SHA instead of a
      floating tag (`actions/checkout`, `actions/setup-python`,
      `docker/setup-qemu-action`, `docker/setup-buildx-action`,
      `docker/metadata-action`, `docker/login-action`,
      `docker/build-push-action`), each with a trailing `# v<N>`
      comment naming the tag the pinned SHA corresponds to. Verify by
      confirming each SHA via `git ls-remote --tags
      https://github.com/<org>/<repo>.git <tag>` resolves to the exact
      SHA used (not a `^{}`-peeled annotated-tag object), and that the
      workflow YAML still parses (`python -c "import yaml;
      yaml.safe_load(open('.github/workflows/docker.yml'))"`).

## 5. Dependency cleanup

- [x] 5.1 Remove `httpx2==2.13.1` from `requirements-dev.txt`; add
      `httpx` as an explicit direct dependency (pinned to the version
      currently resolved transitively via `python-keycloak`, confirmed
      with `pip show httpx` in the project's venv). Verify
      `pip install -r requirements-dev.txt` succeeds and the full test
      suite still passes (FastAPI's `TestClient`, used throughout,
      depends on `httpx`).

## 6. Full-suite verification

- [x] 6.1 Run the full test suite (`pytest`) and confirm it passes,
      including every test updated or added above.

## Workflow follow-up

- Installing `httpx==0.29.0` fresh now surfaces a
  `StarletteDeprecationWarning: Using httpx with starlette.testclient is
  deprecated; install httpx2 instead` — confirms `httpx2` (removed in
  task 5.1) is genuinely the future replacement for `httpx`, not just
  an unused stray package, consistent with what was confirmed during
  the original review (a legitimate pre-release of `httpx`'s real v2,
  published by the same author). Not a blocker today (the suite
  passes; `httpx2` is still pre-release), but revisit migrating
  `TestClient` usage to `httpx2` once it's stable/non-pre-release.
- Add the new `rate_limiting.admin_log_level` section to the local,
  gitignored `config/config.yaml` (mirroring
  `config/config.example.yaml`'s new content) — this repo's committed
  example file is updated by this change, but the user's own local/
  production `config.yaml` is not, since it's gitignored and
  host-mounted per openspec/specs/repository-plan.md.
- Optionally add `ENABLE_DOCS=true` to a local `.env` for local
  development convenience; leave unset (or `false`) in production.
- Archive this change once implementation and the above are confirmed.
  This is the last of the 5 planned security-remediation batches
  (A-E); once archived, push the accumulated commits and tag a new
  release per the user's standing instruction, then verify in
  production.
