"""Config precedence contract.

README ("Configuration") documents three sources in priority order:

    1. Environment variables  (highest)
    2. shield_config.json
    3. Defaults

and repeats it under the JSON example: "Environment variables take
precedence over shield_config.json. This makes it easy to override
settings via -e flags in Docker or CI pipelines without modifying config
files."  The README's own Docker example mounts shield_config.json and
sets -e SHIELD_RISK_THRESHOLD — the env var must win.

These tests pin that contract for every documented knob.
"""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

# Heavy native deps are not needed for config parsing
sys.modules.setdefault("torch", MagicMock())
sys.modules.setdefault("transformers", MagicMock())

from shield_mcp.utils.config import Config  # noqa: E402

ENV_KEYS = [
    "SHIELD_RISK_THRESHOLD",
    "SHIELD_LOG_DIR",
    "SHIELD_MODEL_NAME",
    "HF_HOME",
    "SHIELD_OFFLINE_MODE",
]


def _clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def _write_json_config(tmp_path: Path, data: dict):
    (tmp_path / "shield_config.json").write_text(json.dumps(data))


def test_env_beats_json_risk_threshold(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    _write_json_config(tmp_path, {"risk_threshold": 0.9})
    monkeypatch.setenv("SHIELD_RISK_THRESHOLD", "0.3")

    assert Config().risk_threshold == 0.3


def test_env_beats_json_log_dir(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    json_dir = tmp_path / "json-logs"
    env_dir = tmp_path / "env-logs"
    _write_json_config(tmp_path, {"log_dir": str(json_dir)})
    monkeypatch.setenv("SHIELD_LOG_DIR", str(env_dir))

    cfg = Config()
    assert cfg.log_dir == env_dir
    assert cfg.log_file == env_dir / "shield.log"


def test_env_beats_json_model_name(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    _write_json_config(tmp_path, {"model_name": "json/model"})
    monkeypatch.setenv("SHIELD_MODEL_NAME", "env/model")

    assert Config().model_name == "env/model"


def test_hf_home_beats_json_model_cache_dir(tmp_path, monkeypatch):
    # README: model_cache_dir is "(overridden by HF_HOME env var)"
    _clean_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    _write_json_config(tmp_path, {"model_cache_dir": "/json/models"})
    monkeypatch.setenv("HF_HOME", "/env/hf")

    assert Config().model_cache_dir == Path("/env/hf")


def test_env_beats_json_offline_mode(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    _write_json_config(tmp_path, {"offline_mode": False})
    monkeypatch.setenv("SHIELD_OFFLINE_MODE", "true")

    assert Config().offline_mode is True


def test_json_beats_defaults(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    _write_json_config(
        tmp_path,
        {"risk_threshold": 0.4, "model_name": "json/model", "offline_mode": True},
    )

    cfg = Config()
    assert cfg.risk_threshold == 0.4
    assert cfg.model_name == "json/model"
    assert cfg.offline_mode is True


def test_unmatched_env_keys_leave_json_values(tmp_path, monkeypatch):
    # Only some env vars set: the rest must still come from the JSON file.
    _clean_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    _write_json_config(tmp_path, {"risk_threshold": 0.4, "model_name": "json/model"})
    monkeypatch.setenv("SHIELD_RISK_THRESHOLD", "0.3")

    cfg = Config()
    assert cfg.risk_threshold == 0.3
    assert cfg.model_name == "json/model"


def test_defaults_apply_when_nothing_set(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.chdir(tmp_path)

    cfg = Config()
    assert cfg.risk_threshold == 0.7
    assert cfg.model_name == "protectai/deberta-v3-base-prompt-injection-v2"
    assert cfg.offline_mode is False
