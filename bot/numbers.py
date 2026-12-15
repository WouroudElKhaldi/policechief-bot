"""Turn OCR'd resource text like '80.2M', '1,234', '3.5K', 'l0.4M' into integers."""
from __future__ import annotations

import re

_SUFFIX = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000, "G": 1_000_000_000}
# Common OCR confusions inside numbers
_FIX = str.maketrans({"O": "0", "o": "0", "D": "0", "l": "1", "I": "1", "|": "1",
                      "S": "5", "s": "5", "Z": "2", "z": "2"})
_NUM = re.compile(r"(\d+(?:[.,]\d+)*)\s*([KMBG])?", re.IGNORECASE)


def parse_amount(text: str | None) -> int | None:
    """Return the first amount found in `text`, or None if nothing readable."""
    if not text:
        return None
    raw = text.strip()
    # Fix confusions only in the numeric part, keep a trailing suffix letter intact
    m_suffix = re.search(r"([KMBGkmbg])\s*$", raw)
    suffix = m_suffix.group(1).upper() if m_suffix else None
    body = raw[: m_suffix.start()] if m_suffix else raw
    body = body.translate(_FIX)
    m = _NUM.search(body)
    if not m:
        return None
    digits = m.group(1)
    if suffix is None and m.group(2):
        suffix = m.group(2).upper()

    if suffix:
        # With a suffix, the separator is a decimal point: "80.2M" / "80,2M"
        value = float(digits.replace(",", "."))
        return int(round(value * _SUFFIX[suffix]))
    # Without suffix, separators are thousands separators: "1,234,567"
    return int(re.sub(r"[.,]", "", digits))


def fmt(n: int | float | None) -> str:
    """Human format: 80200000 -> '80.2M'."""
    if n is None:
        return "?"
    for size, unit in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K")):
        if abs(n) >= size:
            return f"{n / size:.1f}{unit}"
    return str(int(n))
