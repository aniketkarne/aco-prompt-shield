import os
import json
from pathlib import Path

def _get_version() -> str:
    """Read version from pyproject.toml via importlib.metadata (single source of truth)."""
    try:
        from importlib.metadata import version
        return version("aco-prompt-shield")
    except Exception:
        return "unknown"


class Config:
    """
    Runtime configuration.

    Precedence, highest first — this is the contract the README documents:

        1. Environment variables
        2. shield_config.json (working directory)
        3. Built-in defaults

    Earlier versions loaded the environment first and then let the JSON
    file override it, so the `-e` overrides shown in the README's Docker
    example were silently ignored whenever a shield_config.json was
    mounted next to them.
    """

    def __init__(self):
        # 3. Built-in defaults
        self.risk_threshold = 0.7
        self.model_name = "protectai/deberta-v3-base-prompt-injection-v2"
        self.offline_mode = False
        self.log_dir = Path.home() / ".shield-mcp" / "logs"
        self.model_cache_dir = Path.home() / ".cache" / "huggingface"

        # 2. shield_config.json overrides the defaults
        self._load_local_config()
        # 1. Environment variables win over everything
        self._apply_env_overrides()

        self.log_file = self.log_dir / "shield.log"
        self._ensure_dirs()

    def _load_local_config(self):
        """JSON file config overrides defaults."""
        config_path = Path("shield_config.json")
        if config_path.exists():
            try:
                with open(config_path, "r") as f:
                    data = json.load(f)
                    self.risk_threshold = float(data.get("risk_threshold", self.risk_threshold))
                    if "log_dir" in data:
                        self.log_dir = Path(data["log_dir"])
                    if "model_name" in data:
                        self.model_name = data["model_name"]
                    if "model_cache_dir" in data:
                        self.model_cache_dir = Path(data["model_cache_dir"])
                    if "offline_mode" in data:
                        self.offline_mode = bool(data["offline_mode"])
            except Exception as e:
                print(f"Error loading config: {e}")

    def _apply_env_overrides(self):
        """Environment variables take precedence over the JSON config."""
        env = os.environ
        if "SHIELD_RISK_THRESHOLD" in env:
            self.risk_threshold = float(env["SHIELD_RISK_THRESHOLD"])
        if "SHIELD_LOG_DIR" in env:
            self.log_dir = Path(env["SHIELD_LOG_DIR"])
        if "SHIELD_MODEL_NAME" in env:
            self.model_name = env["SHIELD_MODEL_NAME"]
        if "HF_HOME" in env:
            self.model_cache_dir = Path(env["HF_HOME"])
        if "SHIELD_OFFLINE_MODE" in env:
            self.offline_mode = env["SHIELD_OFFLINE_MODE"].lower() in ("true", "1", "yes")

    def _ensure_dirs(self):
        self.log_dir.mkdir(parents=True, exist_ok=True)


# Global instance
config = Config()
