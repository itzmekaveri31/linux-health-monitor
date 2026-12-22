"""Load thresholds from a JSON configuration file."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, Dict

from .checks import Thresholds, ThresholdError


class ConfigError(ValueError):
    """Raised when a configuration file is missing or invalid."""


def load_thresholds(path: str) -> Thresholds:
    """Read ``{"thresholds": {...}}`` from ``path`` and return validated thresholds."""
    try:
        with open(path, encoding="utf-8") as handle:
            data: Any = json.load(handle)
    except OSError as exc:
        raise ConfigError(f"cannot read config {path}: {exc.strerror or exc}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError(f"{path}: top level must be a JSON object")
    section = data.get("thresholds", {})
    if not isinstance(section, dict):
        raise ConfigError(f"{path}: 'thresholds' must be an object")

    known = set(Thresholds.field_names())
    unknown = sorted(set(section) - known)
    if unknown:
        raise ConfigError(f"{path}: unknown threshold(s): {', '.join(unknown)}")

    values: Dict[str, float] = {}
    for key, raw in section.items():
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ConfigError(f"{path}: threshold '{key}' must be a number")
        values[key] = float(raw)

    try:
        return replace(Thresholds(), **values).validate()
    except ThresholdError as exc:
        raise ConfigError(f"{path}: {exc}") from exc
