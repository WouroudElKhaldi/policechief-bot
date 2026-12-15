"""JSON files that survive a crash, and that never pretend to be empty when they are damaged."""
from __future__ import annotations

import json
import os
from pathlib import Path


class DamagedFile(Exception):
    """The file exists but can't be read. The caller decides what is safe; it is never treated as empty."""


def read_json(path: Path):
    """The contents, or None when the file doesn't exist yet. A damaged file is kept as *.damaged and reported."""
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except ValueError as e:      # cut-off JSON or broken text
        path.replace(path.with_name(path.name + ".damaged"))
        raise DamagedFile(f"{path.name} was damaged (kept as {path.name}.damaged)") from e


def write_json(path: Path, data) -> None:
    """Writes next to the file and swaps it in, so a crash leaves the old version, never half of the new one."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)
