"""T0: configuration reads os.environ only."""
from datetime import date
from pathlib import Path

import pytest

import app.config as config_module
from app.config import ConfigError, get_config, parse_ai_enabled


def test_defaults():
    c = get_config({})
    assert c.as_of == date(2026, 12, 10)
    assert c.ai_enabled is False
    assert c.data_dir == config_module.REPO_ROOT / "data" / "toolA_coaching"
    assert c.ai_provider == "stub"


def test_environment_overrides():
    c = get_config({"AS_OF": "2026-12-11", "DATA_DIR": "/tmp/x", "AI_ENABLED": "true", "AI_PROVIDER": "openai_compatible"})
    assert c.as_of == date(2026, 12, 11)
    assert c.data_dir == Path("/tmp/x")
    assert c.ai_enabled is True
    assert c.ai_provider == "openai_compatible"


@pytest.mark.parametrize("value,expected", [
    ("false", False), ("False", False), ("0", False), ("true", True), ("TRUE", True), ("1", True),
    (" true ", True), ("yes", False), ("on", False), ("", False), ("garbage", False), (None, False),
])
def test_ai_enabled_parsing(value, expected):
    assert parse_ai_enabled(value) is expected


def test_bad_as_of_is_rejected():
    with pytest.raises(ConfigError):
        get_config({"AS_OF": "10/12/2026"})


def test_api_key_never_in_repr():
    assert "secret-key" not in repr(get_config({"AI_API_KEY": "secret-key"}))


def test_config_reads_environment_only_no_env_file_parser():
    source = Path(config_module.__file__).read_text()
    assert "dotenv" not in source
    assert "open(" not in source
    assert "read_text" not in source and "environ" in source


def test_default_reads_real_environment(monkeypatch):
    monkeypatch.setenv("AS_OF", "2026-01-02")
    assert get_config().as_of == date(2026, 1, 2)
