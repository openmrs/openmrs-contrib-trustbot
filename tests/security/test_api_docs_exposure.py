"""Security-focused tests for FastAPI's auto-generated docs endpoints.

Through the real app (src.main), mirroring test_admin_log_level.py's
pattern: confirms the full wiring (config + env vars) controls whether
/docs, /redoc, and /openapi.json are reachable. Per the
api-docs-exposure spec: disabled by default, enabled via
admin.enable_docs (config.yaml) or ENABLE_DOCS (env, which overrides
the config value).
"""

import importlib
import sys
from contextlib import contextmanager

from fastapi.testclient import TestClient

CONFIG_YAML = """
discourse:
  base_url: "https://talk.openmrs.org"
keycloak:
  base_url: "https://id.openmrs.org"
  realm: "OpenMRS"
slack:
  trusted_channel_id: "C0123456789"
rate_limiting:
  discourse_webhook:
    max_requests: 60
    window_seconds: 60
  slack_commands:
    max_requests: 10
    window_seconds: 60
  admin_log_level:
    max_requests: 30
    window_seconds: 60
admin:
  enable_docs: {enable_docs}
database:
  path: "{db_path}"
"""


@contextmanager
def make_app_client(tmp_path, monkeypatch, *, config_enable_docs: bool, env_override: str | None):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        CONFIG_YAML.format(
            enable_docs=str(config_enable_docs).lower(), db_path=tmp_path / "audit.db"
        )
    )

    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    monkeypatch.setenv("KEYCLOAK_CLIENT_ID", "dummy-client-id")
    monkeypatch.setenv("KEYCLOAK_CLIENT_SECRET", "dummy-client-secret")
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-dummy-token")
    monkeypatch.setenv("SLACK_SIGNING_SECRET", "dummy-signing-secret")
    monkeypatch.setenv("DISCOURSE_API_KEY", "dummy-discourse-api-key")
    monkeypatch.setenv("DISCOURSE_API_USERNAME", "dummy-discourse-api-username")
    monkeypatch.setenv("DISCOURSE_WORKFLOW_SECRET", "dummy-workflow-secret")
    monkeypatch.setenv("DISCOURSE_WEBHOOK_SECRET", "dummy-webhook-secret")
    monkeypatch.setenv("ADMIN_API_TOKEN", "dummy-admin-token")

    if env_override is None:
        monkeypatch.delenv("ENABLE_DOCS", raising=False)
    else:
        monkeypatch.setenv("ENABLE_DOCS", env_override)

    sys.modules.pop("src.main", None)
    main = importlib.import_module("src.main")

    with TestClient(main.app) as client:
        yield client

    sys.modules.pop("src.main", None)


def test_docs_disabled_by_default(tmp_path, monkeypatch):
    with make_app_client(tmp_path, monkeypatch, config_enable_docs=False, env_override=None) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_docs_enabled_via_config(tmp_path, monkeypatch):
    with make_app_client(tmp_path, monkeypatch, config_enable_docs=True, env_override=None) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/redoc").status_code == 200
        assert client.get("/openapi.json").status_code == 200


def test_env_var_true_overrides_false_config(tmp_path, monkeypatch):
    with make_app_client(tmp_path, monkeypatch, config_enable_docs=False, env_override="true") as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/redoc").status_code == 200
        assert client.get("/openapi.json").status_code == 200


def test_env_var_false_overrides_true_config(tmp_path, monkeypatch):
    with make_app_client(tmp_path, monkeypatch, config_enable_docs=True, env_override="false") as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404
