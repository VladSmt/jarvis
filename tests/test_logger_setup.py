"""Unit tests for core.logger_setup."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from core.logger_setup import LOG_FORMAT, _ColoredFormatter, _parse_level, setup_logging


@pytest.fixture(autouse=True)
def _clean_root_logger():
    """Reset the root logger before and after every test."""
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.WARNING)
    yield
    root.handlers.clear()
    root.setLevel(logging.WARNING)


# ---------------------------------------------------------------------------
# setup_logging
# ---------------------------------------------------------------------------

class TestSetupLogging:
    """Core behaviour of setup_logging()."""

    def test_creates_two_handlers(self, tmp_path):
        """Console + file handlers are both attached to the root logger."""
        config = _cfg(tmp_path)
        setup_logging(config)

        root = logging.getLogger()
        assert len(root.handlers) == 2

    def test_console_handler_uses_colored_formatter(self, tmp_path):
        """The console handler uses the custom _ColoredFormatter."""
        config = _cfg(tmp_path)
        setup_logging(config)

        root = logging.getLogger()
        console = _handler_of_type(root, logging.StreamHandler)
        assert isinstance(console.formatter, _ColoredFormatter)

    def test_file_handler_writes_to_configured_path(self, tmp_path):
        """The file handler targets the path from config."""
        log_file = tmp_path / "logs" / "test.log"
        config = _cfg(tmp_path, log_file=str(log_file))
        setup_logging(config)

        root = logging.getLogger()
        fh = _handler_of_type(root, logging.FileHandler)
        assert Path(fh.baseFilename) == log_file

    def test_log_file_directory_auto_created(self, tmp_path):
        """Missing parent directory for the log file is created."""
        log_file = tmp_path / "deep" / "nested" / "jarvis.log"
        config = _cfg(tmp_path, log_file=str(log_file))
        setup_logging(config)

        assert log_file.parent.exists()

    def test_file_handler_uses_overwrite_mode(self, tmp_path):
        """The file handler opens the log in 'w' mode (overwrite)."""
        log_file = tmp_path / "jarvis.log"
        config = _cfg(tmp_path, log_file=str(log_file))
        setup_logging(config)

        fh = _handler_of_type(logging.getLogger(), logging.FileHandler)
        assert fh.mode == "w"

    def test_console_level_respected(self, tmp_path):
        """Console handler level matches config['logging']['console_level']."""
        config = _cfg(tmp_path, console_level="WARNING")
        setup_logging(config)

        console = _handler_of_type(logging.getLogger(), logging.StreamHandler)
        assert console.level == logging.WARNING

    def test_file_level_respected(self, tmp_path):
        """File handler level matches config['logging']['file_level']."""
        config = _cfg(tmp_path, file_level="ERROR")
        setup_logging(config)

        fh = _handler_of_type(logging.getLogger(), logging.FileHandler)
        assert fh.level == logging.ERROR

    def test_root_level_is_most_permissive(self, tmp_path):
        """Root logger level is set to the min of console and file levels."""
        config = _cfg(tmp_path, console_level="WARNING", file_level="DEBUG")
        setup_logging(config)

        root = logging.getLogger()
        assert root.level == logging.DEBUG

    def test_idempotent(self, tmp_path):
        """Calling setup_logging twice does not duplicate handlers."""
        config = _cfg(tmp_path)
        setup_logging(config)
        setup_logging(config)

        root = logging.getLogger()
        assert len(root.handlers) == 2

    def test_format_string_matches_spec(self, tmp_path):
        """Both handlers use the SRS §7.3 format string."""
        config = _cfg(tmp_path)
        setup_logging(config)

        root = logging.getLogger()
        for handler in root.handlers:
            assert handler.formatter._fmt == LOG_FORMAT

    def test_module_logger_writes_to_file(self, tmp_path):
        """A module-level logger message appears in the log file."""
        log_file = tmp_path / "jarvis.log"
        config = _cfg(tmp_path, log_file=str(log_file))
        setup_logging(config)

        test_logger = logging.getLogger("test_module")
        test_logger.info("hello from test")

        # Flush the file handler
        for handler in logging.getLogger().handlers:
            handler.flush()

        content = log_file.read_text(encoding="utf-8")
        assert "hello from test" in content
        assert "test_module" in content


# ---------------------------------------------------------------------------
# _parse_level
# ---------------------------------------------------------------------------

class TestParseLevel:
    """Tests for the level string parser."""

    @pytest.mark.parametrize("name,expected", [
        ("DEBUG", logging.DEBUG),
        ("info", logging.INFO),
        ("Warning", logging.WARNING),
        ("ERROR", logging.ERROR),
        ("CRITICAL", logging.CRITICAL),
    ])
    def test_valid_level_names(self, name, expected):
        assert _parse_level(name) == expected

    def test_integer_passthrough(self):
        assert _parse_level(logging.DEBUG) == logging.DEBUG

    def test_unknown_level_raises(self):
        with pytest.raises(ValueError, match="Unknown log level"):
            _parse_level("NONEXISTENT")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _cfg(
    tmp_path: Path,
    console_level: str = "INFO",
    file_level: str = "DEBUG",
    log_file: str | None = None,
) -> dict:
    """Build a minimal Jarvis config dict for testing."""
    if log_file is None:
        log_file = str(tmp_path / "jarvis.log")
    return {
        "logging": {
            "console_level": console_level,
            "file_level": file_level,
            "log_file": log_file,
        }
    }


def _handler_of_type(logger: logging.Logger, handler_type: type) -> logging.Handler:
    """Return the first handler of the given type, or fail."""
    for h in logger.handlers:
        if type(h) is handler_type:
            return h
    pytest.fail(f"No handler of type {handler_type.__name__} found")
