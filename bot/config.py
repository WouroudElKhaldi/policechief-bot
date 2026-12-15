"""Settings = config/settings.yaml + live overrides from the dashboard (data/overrides.json).

Only the keys in EDITABLE can be changed from the dashboard, each with a validator.
`limits.real_money` is deliberately absent: nothing can turn real-money spending on.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import yaml

from . import CONFIG_DIR, DATA_DIR

OVERRIDES = DATA_DIR / "overrides.json"


def _int(lo, hi):
    def v(x):
        x = int(x)
        if not lo <= x <= hi:
            raise ValueError(f"must be between {lo} and {hi}")
        return x
    return v


def _bool(x):
    if isinstance(x, bool):
        return x
    if str(x).lower() in ("true", "1", "on", "yes"):
        return True
    if str(x).lower() in ("false", "0", "off", "no"):
        return False
    raise ValueError("must be true/false")


def _mode(x):
    x = str(x).lower()
    if x not in ("off", "ask", "auto"):
        raise ValueError("must be off, ask or auto")
    return x


def _hours(x):
    if not (isinstance(x, (list, tuple)) and len(x) == 2):
        raise ValueError("must be [start, end]")
    return [_int(0, 24)(x[0]), _int(0, 24)(x[1])]


EDITABLE = {
    "limits.gems_per_day": _int(0, 10_000),
    "limits.allow_pvp": _bool,
    "combat.criminal_max_level": _int(1, 40),
    "combat.crime_boss_max_level": _int(1, 6),
    "resources.electricity.floor": _int(0, 10**12),
    "resources.electricity.daily_spend_max_pct": _int(0, 100),
    "resources.gas.floor": _int(0, 10**12),
    "resources.gas.daily_spend_max_pct": _int(0, 100),
    "resources.cash.floor": _int(0, 10**12),
    "resources.ammo.floor": _int(0, 10**12),
    "behaviour.autopilot_mode": _mode,
    "behaviour.dry_run": _bool,
    "behaviour.session_minutes": _int(5, 600),
    "behaviour.active_hours": _hours,
    "deepseek.think_every_seconds": _int(30, 3600),
    "survey.enabled": _bool,
}
# chores.<name>.enabled / chores.<name>.every_minutes are editable for every chore
CHORE_FIELDS = {"enabled": _bool, "every_minutes": _int(1, 10_000)}


def _get(d: dict, dotted: str):
    for p in dotted.split("."):
        d = d[p]
    return d


def _set(d: dict, dotted: str, value) -> None:
    parts = dotted.split(".")
    for p in parts[:-1]:
        d = d.setdefault(p, {})
    d[parts[-1]] = value


def validate(key: str, value, base: dict):
    if key in EDITABLE:
        return EDITABLE[key](value)
    parts = key.split(".")
    if len(parts) == 3 and parts[0] == "chores" and parts[1] in base.get("chores", {}) \
            and parts[2] in CHORE_FIELDS:
        return CHORE_FIELDS[parts[2]](value)
    raise KeyError(f"'{key}' can't be changed from the dashboard")


def load_overrides(path: Path = OVERRIDES) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def load_settings(path: Path | None = None, overrides_path: Path = OVERRIDES) -> dict:
    base = yaml.safe_load((path or CONFIG_DIR / "settings.yaml").read_text(encoding="utf-8"))
    merged = copy.deepcopy(base)
    for key, value in load_overrides(overrides_path).items():
        try:
            _set(merged, key, validate(key, value, base))
        except (KeyError, ValueError):
            continue   # ignore stale/invalid overrides
    merged["limits"]["real_money"] = "forbidden"
    return merged


def save_override(key: str, value, settings: dict, overrides_path: Path = OVERRIDES):
    """Validate, persist and apply one change. Returns the clean value."""
    clean = validate(key, value, settings)
    data = load_overrides(overrides_path)
    data[key] = clean
    overrides_path.parent.mkdir(parents=True, exist_ok=True)
    overrides_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    _set(settings, key, clean)
    return clean


def editable_view(settings: dict) -> dict:
    """What the Settings page shows."""
    out = {k: _get(settings, k) for k in EDITABLE}
    for name, c in settings.get("chores", {}).items():
        out[f"chores.{name}.enabled"] = c.get("enabled", False)
        out[f"chores.{name}.every_minutes"] = c.get("every_minutes", 60)
    return out
