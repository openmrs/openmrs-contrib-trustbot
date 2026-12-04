# api-docs-exposure Specification

## Purpose

Controls whether FastAPI's auto-generated interactive API documentation
(`/docs`, `/redoc`) and raw OpenAPI schema (`/openapi.json`) are
reachable, since they enumerate every endpoint, parameter, and
request/response shape in detail that is unnecessary to expose
publicly in production.

## Requirements

### Requirement: API documentation endpoints are disabled by default
The system SHALL NOT serve `/docs`, `/redoc`, or `/openapi.json` unless
explicitly enabled via `admin.enable_docs` (`config.yaml`) or the
`ENABLE_DOCS` environment variable, which defaults to disabled.

#### Scenario: Default configuration
- **WHEN** the service starts with no `admin.enable_docs` setting and
  no `ENABLE_DOCS` environment variable set
- **THEN** `GET /docs`, `GET /redoc`, and `GET /openapi.json` all
  respond with HTTP 404

### Requirement: API documentation endpoints can be explicitly enabled
Setting `admin.enable_docs: true` in `config.yaml`, or the
`ENABLE_DOCS` environment variable to a truthy value, SHALL make
`/docs`, `/redoc`, and `/openapi.json` reachable — for local
development use, where the environment variable overrides the config
file's value exactly as `DRY_RUN` does for `dry_run`.

#### Scenario: Explicitly enabled via config
- **WHEN** the service starts with `admin.enable_docs: true` in
  `config.yaml` and no `ENABLE_DOCS` override
- **THEN** `GET /docs`, `GET /redoc`, and `GET /openapi.json` all
  respond normally

#### Scenario: Environment variable overrides config
- **WHEN** the service starts with `admin.enable_docs: false` in
  `config.yaml` but `ENABLE_DOCS=true` set in the environment
- **THEN** `GET /docs`, `GET /redoc`, and `GET /openapi.json` all
  respond normally
