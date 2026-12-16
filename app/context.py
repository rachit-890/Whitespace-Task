"""RuleContext: the read-only handle that rule functions receive. Rules never see roles."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional

from app.config import Config, get_config
from app.loader import load_raw
from app.store import Store
from app.validation import validate


@dataclass(frozen=True)
class RuleContext:
    store: Store
    as_of: date


def build_context(config: Optional[Config] = None) -> RuleContext:
    """Load the CSVs (read-only), validate, and build the in-memory store."""
    config = config or get_config()
    raw = load_raw(config.data_dir)
    clean = validate(raw, config.as_of)
    return RuleContext(store=Store(clean), as_of=config.as_of)
