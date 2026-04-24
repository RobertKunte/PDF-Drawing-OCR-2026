"""Load and validate YAML configuration."""

import logging
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

_DEFAULT_CONFIG: dict[str, Any] = {
    "engines": {
        "tesseract": {"enabled": True, "lang": "deu+eng"},
        "ollama": {
            "enabled": False,
            "model": "qwen2.5-vl:7b",
            "base_url": "http://localhost:11434",
            "prompt": (
                "Extract all text from this technical engineering drawing. "
                "Return only the recognized text, preserve layout where possible. "
                "The drawing may contain German text."
            ),
        },
        "paddleocr": {"enabled": False, "lang": "de"},
    },
    "pdf": {"dpi": 300},
    "paths": {"input": "./tests/test-drawings", "output": "./output"},
}


def _deep_merge(base: dict, override: dict) -> dict:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(config_path: Path | None = None) -> dict[str, Any]:
    """Return merged config (defaults + file overrides)."""
    if config_path is None:
        config_path = Path("config.yaml")

    config = dict(_DEFAULT_CONFIG)

    if config_path.exists():
        with config_path.open(encoding="utf-8") as fh:
            user_cfg = yaml.safe_load(fh) or {}
        config = _deep_merge(config, user_cfg)
        logger.debug("Loaded config from %s", config_path)
    else:
        logger.warning("Config file %s not found, using defaults.", config_path)

    return config
