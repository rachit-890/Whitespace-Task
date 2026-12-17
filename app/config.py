"""Configuration. Reads os.environ only (no .env parser, no extra packages).

.env.example is a template of variable names: export them in the shell.
The as-of date comes from here; calculations never read the system date.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Mapping, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
VERSION = "0.3.0"  # Phase 3 / T3: API with role enforcement
DEFAULT_AS_OF = "2026-12-10"
DEFAULT_DATA_DIR = REPO_ROOT / "data" / "toolA_coaching"

_TRUE = {"true", "1"}


class ConfigError(ValueError):
    """A configuration value could not be used."""


def parse_ai_enabled(value: Optional[str]) -> bool:
    """AI_ENABLED accepts true/1 (on) and false/0 (off), case-insensitive.

    Anything else, including a missing value, counts as off (requirements R11.1).
    """
    if value is None:
        return False
    return value.strip().lower() in _TRUE


@dataclass(frozen=True)
class Config:
    as_of: date
    data_dir: Path
    ai_enabled: bool
    ai_provider: str
    ai_base_url: str
    ai_model: str
    ai_api_key: str = field(default="", repr=False)  # never printed


def get_config(environ: Optional[Mapping[str, str]] = None) -> Config:
    env = os.environ if environ is None else environ
    raw_as_of = env.get("AS_OF", DEFAULT_AS_OF).strip()
    try:
        as_of = date.fromisoformat(raw_as_of)
    except ValueError as exc:
        raise ConfigError(f"AS_OF must be an ISO date (YYYY-MM-DD), got {raw_as_of!r}") from exc
    raw_dir = env.get("DATA_DIR", "").strip()
    data_dir = Path(raw_dir).expanduser() if raw_dir else DEFAULT_DATA_DIR
    return Config(
        as_of=as_of,
        data_dir=data_dir,
        ai_enabled=parse_ai_enabled(env.get("AI_ENABLED")),
        ai_provider=env.get("AI_PROVIDER", "stub").strip() or "stub",
        ai_base_url=env.get("AI_BASE_URL", "").strip(),
        ai_model=env.get("AI_MODEL", "").strip(),
        ai_api_key=env.get("AI_API_KEY", ""),
    )
