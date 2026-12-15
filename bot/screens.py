"""Screen map = config/screens.yaml with your calibration (data/calibration.yaml) on top."""
from __future__ import annotations

import copy

import yaml

from . import CONFIG_DIR, DATA_DIR


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_screens() -> dict:
    base = yaml.safe_load((CONFIG_DIR / "screens.yaml").read_text(encoding="utf-8"))
    cal_path = DATA_DIR / "calibration.yaml"
    cal = (yaml.safe_load(cal_path.read_text(encoding="utf-8")) if cal_path.exists() else {}) or {}
    merged = _merge(base, cal)
    # Remember which buttons were really calibrated: LIVE mode refuses placeholder coordinates
    done = set(cal.get("buttons", {}))
    for group in ("resource_tab", "troop_tab", "squad_slot"):
        done |= {f"{group}.{k}" for k in cal.get(group, {})}
    merged["_calibrated"] = sorted(done)
    return merged
