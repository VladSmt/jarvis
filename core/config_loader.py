"""Configuration loader for Jarvis.

Loads settings from a YAML configuration file and merges them with
hard-coded defaults so that every key is guaranteed to exist at runtime.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hard-coded defaults — SRS §9.1
# ---------------------------------------------------------------------------
_DEFAULTS: dict[str, Any] = {
    "activation": {
        "mode": "wake_word",
        "timeout_seconds": 10,
    },
    "wake_word": {
        "phrase": "джарвіс",
    },
    "ptt": {
        "hotkey": "ctrl+alt+space",
    },
    "stt": {
        "model_path": "model_uk",
        "sample_rate": 16000,
        "block_size": 8000,
    },
    "nlu": {
        "embedding_model": "paraphrase-multilingual-MiniLM-L12-v2",
        "similarity_threshold": 0.55,
    },
    "llm": {
        "enabled": True,
        "api_key": "",
        "model": "gpt-3.5-turbo",
        "system_prompt": "Ти — розумний асистент. Відповідай коротко і українською.",
        "timeout_seconds": 15,
    },
    "audio": {
        "mixer_frequency": 44100,
        "mixer_buffer": 512,
        "sounds_dir": "assets/sounds",
    },
    "ui": {
        "icon_path": "assets/icon.png",
        "show_console": True,
    },
    "logging": {
        "console_level": "INFO",
        "file_level": "DEBUG",
        "log_file": "logs/jarvis.log",
    },
    "commands": {
        "registry": {
            "увімкни світло": "light_on",
            "люмус": "light_on",
            "вимкни світло": "light_off",
            "нокс": "light_off",
            "відкрий браузер": "browser_open",
            "гугл": "browser_open",
        },
    },
}


class ConfigurationError(Exception):
    """Raised when the configuration file is invalid or cannot be loaded."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge *override* into *base*.

    Values in *override* take precedence.  If both values for the same key
    are dicts, they are merged recursively; otherwise the override wins.

    Returns a **new** dict — neither input is mutated.
    """
    merged = base.copy()
    for key, value in override.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_config(path: str | os.PathLike = "config.yaml") -> dict[str, Any]:
    """Load and return the Jarvis configuration.

    Args:
        path: Path to the YAML configuration file.  Defaults to
            ``config.yaml`` relative to the current working directory.

    Returns:
        A dict with all configuration keys guaranteed to be present.
        Keys missing from the YAML file are filled with hard-coded defaults.

    Raises:
        ConfigurationError: If the file does not exist, cannot be parsed,
            or contains non-dict top-level content.
    """
    config_path = Path(path)

    if not config_path.exists():
        raise ConfigurationError(
            f"Configuration file not found: {config_path.resolve()}"
        )

    try:
        raw_text = config_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigurationError(
            f"Cannot read configuration file: {exc}"
        ) from exc

    try:
        user_config = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise ConfigurationError(
            f"Invalid YAML in configuration file: {exc}"
        ) from exc

    # yaml.safe_load returns None for an empty file
    if user_config is None:
        logger.warning("Configuration file is empty — using all defaults.")
        user_config = {}

    if not isinstance(user_config, dict):
        raise ConfigurationError(
            "Configuration file must contain a YAML mapping at the top level, "
            f"got {type(user_config).__name__}."
        )

    merged = _deep_merge(_DEFAULTS, user_config)
    logger.debug("Configuration loaded from %s", config_path.resolve())
    return merged
