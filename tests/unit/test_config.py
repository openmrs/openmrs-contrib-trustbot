from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from src.config import load_config

EXAMPLE_CONFIG = Path(__file__).parents[2] / "config" / "config.example.yaml"


def test_load_config_parses_example_file():
    config = load_config(EXAMPLE_CONFIG)

    assert config.keycloak.realm == "OpenMRS"
    assert config.database.path == "/data/audit.db"
    assert config.discourse.base_url == "https://talk.openmrs.org"


def test_dry_run_defaults_to_false_when_absent(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw.pop("dry_run", None)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.dry_run is False


def test_dry_run_parses_true_when_set(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["dry_run"] = True
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.dry_run is True


def test_load_config_uses_config_path_env_var(monkeypatch):
    monkeypatch.setenv("CONFIG_PATH", str(EXAMPLE_CONFIG))

    config = load_config()

    assert config.keycloak.realm == "OpenMRS"


def test_slack_default_log_length_defaults_to_10_when_absent(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["slack"].pop("default_log_length", None)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.slack.default_log_length == 10


def test_slack_default_log_length_respects_explicit_value(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["slack"]["default_log_length"] = 25
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.slack.default_log_length == 25


def test_discourse_replay_window_seconds_defaults_to_300_when_absent(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["discourse"].pop("replay_window_seconds", None)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.discourse.replay_window_seconds == 300


def test_discourse_replay_window_seconds_respects_explicit_value(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["discourse"]["replay_window_seconds"] = 60
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.discourse.replay_window_seconds == 60


def test_discourse_minimum_promotion_trust_level_defaults_to_1_when_absent(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["discourse"].pop("minimum_promotion_trust_level", None)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.discourse.minimum_promotion_trust_level == 1


def test_discourse_minimum_promotion_trust_level_respects_explicit_value(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["discourse"]["minimum_promotion_trust_level"] = 3
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.discourse.minimum_promotion_trust_level == 3


def test_rate_limiting_admin_log_level_parses_from_example_config():
    config = load_config(EXAMPLE_CONFIG)

    assert config.rate_limiting.admin_log_level.max_requests == 30
    assert config.rate_limiting.admin_log_level.window_seconds == 60


def test_rate_limiting_admin_log_level_is_required(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["rate_limiting"].pop("admin_log_level", None)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    with pytest.raises(ValidationError):
        load_config(config_path)


def test_admin_enable_docs_defaults_to_false_when_absent(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["admin"].pop("enable_docs", None)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.admin.enable_docs is False


def test_admin_enable_docs_respects_explicit_true(tmp_path):
    raw = yaml.safe_load(EXAMPLE_CONFIG.read_text())
    raw["admin"]["enable_docs"] = True
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(raw))

    config = load_config(config_path)

    assert config.admin.enable_docs is True
