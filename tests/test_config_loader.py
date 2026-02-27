"""Unit tests for core.config_loader."""

from __future__ import annotations

import pytest

from core.config_loader import ConfigurationError, load_config


class TestLoadConfigValid:
    """Tests with well-formed configuration files."""

    def test_full_config_loads(self, tmp_path):
        """A complete config.yaml is loaded without error."""
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text(
            "activation:\n  mode: ptt\n  timeout_seconds: 5\n",
            encoding="utf-8",
        )
        config = load_config(cfg_file)
        assert config["activation"]["mode"] == "ptt"
        assert config["activation"]["timeout_seconds"] == 5

    def test_partial_config_uses_defaults(self, tmp_path):
        """Missing keys are filled from hard-coded defaults."""
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text(
            "activation:\n  mode: ptt\n",
            encoding="utf-8",
        )
        config = load_config(cfg_file)
        # Explicitly set by user
        assert config["activation"]["mode"] == "ptt"
        # Filled from defaults
        assert config["activation"]["timeout_seconds"] == 10
        # Entire section filled from defaults
        assert config["stt"]["sample_rate"] == 16000
        assert config["nlu"]["similarity_threshold"] == 0.55

    def test_empty_file_returns_all_defaults(self, tmp_path):
        """An empty YAML file returns the full default dict."""
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text("", encoding="utf-8")
        config = load_config(cfg_file)
        assert config["activation"]["mode"] == "wake_word"
        assert config["stt"]["model_path"] == "model_uk"
        assert config["commands"]["registry"]["люмус"] == "light_on"

    def test_nested_override_preserves_siblings(self, tmp_path):
        """Overriding one nested key does not remove its siblings."""
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text(
            "stt:\n  sample_rate: 8000\n",
            encoding="utf-8",
        )
        config = load_config(cfg_file)
        assert config["stt"]["sample_rate"] == 8000
        assert config["stt"]["model_path"] == "model_uk"  # sibling preserved
        assert config["stt"]["block_size"] == 8000  # sibling preserved

    def test_extra_keys_are_kept(self, tmp_path):
        """User-defined keys not present in defaults are preserved."""
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text(
            "custom_section:\n  foo: bar\n",
            encoding="utf-8",
        )
        config = load_config(cfg_file)
        assert config["custom_section"]["foo"] == "bar"


class TestLoadConfigInvalid:
    """Tests that verify error handling for invalid inputs."""

    def test_missing_file_raises(self):
        """A non-existent path raises ConfigurationError."""
        with pytest.raises(ConfigurationError, match="not found"):
            load_config("this_does_not_exist.yaml")

    def test_invalid_yaml_raises(self, tmp_path):
        """Malformed YAML content raises ConfigurationError."""
        cfg_file = tmp_path / "bad.yaml"
        cfg_file.write_text(":\n  - :\n    [invalid", encoding="utf-8")
        with pytest.raises(ConfigurationError, match="Invalid YAML"):
            load_config(cfg_file)

    def test_non_dict_yaml_raises(self, tmp_path):
        """A YAML file whose top-level is a list raises ConfigurationError."""
        cfg_file = tmp_path / "list.yaml"
        cfg_file.write_text("- item1\n- item2\n", encoding="utf-8")
        with pytest.raises(ConfigurationError, match="mapping"):
            load_config(cfg_file)

    def test_scalar_yaml_raises(self, tmp_path):
        """A YAML file containing only a scalar raises ConfigurationError."""
        cfg_file = tmp_path / "scalar.yaml"
        cfg_file.write_text("just a string", encoding="utf-8")
        with pytest.raises(ConfigurationError, match="mapping"):
            load_config(cfg_file)


class TestLoadConfigDefaults:
    """Verify that every default section/key exists when using the real config.yaml."""

    def test_all_default_sections_present(self, tmp_path):
        """All top-level sections from SRS §9.1 exist in the output."""
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text("", encoding="utf-8")
        config = load_config(cfg_file)

        expected_sections = [
            "activation", "wake_word", "ptt", "stt", "nlu",
            "llm", "audio", "ui", "logging", "commands",
        ]
        for section in expected_sections:
            assert section in config, f"Missing default section: {section}"

    def test_command_registry_has_entries(self, tmp_path):
        """The default command registry has the expected entries."""
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text("", encoding="utf-8")
        config = load_config(cfg_file)

        registry = config["commands"]["registry"]
        assert registry["увімкни світло"] == "light_on"
        assert registry["нокс"] == "light_off"
        assert registry["гугл"] == "browser_open"
