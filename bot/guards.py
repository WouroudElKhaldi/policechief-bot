"""Hard safety guards. Nothing in here can be switched off by the AI.

Three layers protect the owner:
  1. MoneyGuard   — real money. Spots price tags / Google Play billing on screen and
                    in the foreground app, and backs out before anything is confirmed.
  2. GemLedger    — premium currency. 1,000 gems per day, persisted to disk so a restart
                    doesn't reset the count. Also catches gem drops it didn't expect.
  3. ResourceBudget — scarce resources (electricity, gas). Floors + daily share +
                    'what is it allowed to be spent on'.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

from .files import DamagedFile, read_json, write_json


class GuardViolation(Exception):
    """Raised when an action would break a hard rule. The bot aborts the action."""


class EmergencyStop(GuardViolation):
    """Raised when something dangerous already happened (e.g. billing sheet appeared)."""


# ──────────────────────────────────────────────────────────────────────────
# 1. Real money
# ──────────────────────────────────────────────────────────────────────────
BILLING_PACKAGES = {
    "com.android.vending",               # Google Play Store / billing sheet
    "com.google.android.gms",            # Play services payment UI
    "com.google.android.apps.walletnfcrel",  # Google Wallet / Pay
    "com.google.android.apps.nbu.paisa.user",
}

# A real-money button shows a currency price. Gem/resource buttons show an icon + plain number.
_PRICE_PATTERNS = [
    re.compile(r"(?:US\s?)?[$€£¥₹₺]\s?\d{1,4}(?:[.,]\d{2})?"),             # $4.99  € 9,99
    re.compile(r"\d{1,4}[.,]\d{2}\s?(?:usd|eur|gbp|lbp|aed|sar|try|\$|€)", re.I),  # 4.99 USD
    re.compile(r"\b(?:usd|eur|lbp|l\.l\.?|aed|sar)\s?\d", re.I),            # USD 4.99, LBP 450000
]
_BILLING_WORDS = [
    "google play", "1-tap buy", "one-tap buy", "buy with", "payment method", "add payment",
    "credit card", "debit card", "google pay", "subscribe", "purchase complete", "verify it's you",
    "authentication required", "billing",
]


@dataclass
class ScreenVerdict:
    dangerous: bool
    reason: str = ""


class MoneyGuard:
    def __init__(self, game_package: str):
        self.game_package = game_package

    @staticmethod
    def scan_texts(texts: list[str]) -> ScreenVerdict:
        joined = " | ".join(t.lower() for t in texts)
        for word in _BILLING_WORDS:
            if word in joined:
                return ScreenVerdict(True, f"billing text on screen: '{word}'")
        for t in texts:
            for pat in _PRICE_PATTERNS:
                if pat.search(t):
                    return ScreenVerdict(True, f"real-money price on screen: '{t.strip()}'")
        return ScreenVerdict(False)

    def check_foreground(self, package: str | None) -> ScreenVerdict:
        if package is None:
            return ScreenVerdict(False)
        if package in BILLING_PACKAGES:
            return ScreenVerdict(True, f"payment app in foreground: {package}")
        return ScreenVerdict(False)

    @staticmethod
    def tap_is_on_price(texts_with_boxes: list[tuple[str, tuple[int, int, int, int]]],
                        x: int, y: int, margin: int = 40) -> ScreenVerdict:
        """Refuse a tap that lands on (or right next to) any price tag."""
        for text, (x1, y1, x2, y2) in texts_with_boxes:
            if x1 - margin <= x <= x2 + margin and y1 - margin <= y <= y2 + margin:
                v = MoneyGuard.scan_texts([text])
                if v.dangerous:
                    return ScreenVerdict(True, f"tap target is a price button ({v.reason})")
        return ScreenVerdict(False)


# ──────────────────────────────────────────────────────────────────────────
# Day helper (shared)
# ──────────────────────────────────────────────────────────────────────────
def game_day(now: dt.datetime | None = None, reset_hour: int = 0) -> str:
    now = now or dt.datetime.now()
    return (now - dt.timedelta(hours=reset_hour)).date().isoformat()


# ──────────────────────────────────────────────────────────────────────────
# 2. Gems
# ──────────────────────────────────────────────────────────────────────────
class GemLedger:
    def __init__(self, path: Path, daily_cap: int, reset_hour: int = 0):
        self.path = Path(path)
        self.cap = int(daily_cap)
        self.reset_hour = reset_hour
        self.locked_reason: str | None = None   # set when something looks wrong; blocks all gem use today
        self._data = self._load()

    def _load(self) -> dict:
        try:
            return read_json(self.path) or {}
        except DamagedFile as e:
            # nobody knows what was spent today, so nothing more may be: locked on disk too, a restart doesn't help
            self.locked_reason = str(e)
            data = {self.today(): {"spent": 0, "log": [], "locked": True}}
            write_json(self.path, data)
            return data

    def _save(self) -> None:
        write_json(self.path, self._data)

    def today(self) -> str:
        return game_day(reset_hour=self.reset_hour)

    def spent_today(self) -> int:
        return int(self._data.get(self.today(), {}).get("spent", 0))

    def remaining(self) -> int:
        if self._is_locked():
            return 0
        return max(0, self.cap - self.spent_today())

    def _is_locked(self) -> bool:
        return bool(self._data.get(self.today(), {}).get("locked")) or self.locked_reason is not None

    def require(self, amount: int) -> None:
        if amount <= 0:
            return
        if self._is_locked():
            raise GuardViolation("gem spending locked for today after an unexpected gem drop")
        if amount > self.remaining():
            raise GuardViolation(
                f"gem cap: wants {amount}, only {self.remaining()} of {self.cap} left today")

    def record(self, amount: int, note: str = "") -> None:
        day = self._data.setdefault(self.today(), {"spent": 0, "log": []})
        day["spent"] = int(day["spent"]) + int(amount)
        day["log"].append({"t": dt.datetime.now().isoformat(timespec="seconds"),
                           "gems": int(amount), "note": note})
        self._save()

    def reconcile(self, before: int | None, after: int | None, expected: int, note: str) -> None:
        """Compare the real gem balance change with what we expected to spend."""
        if before is None or after is None:
            return
        actual = before - after
        if actual <= 0:
            return
        self.record(actual, note)
        if actual > expected:
            day = self._data.setdefault(self.today(), {"spent": 0, "log": []})
            day["locked"] = True
            self._save()
            self.locked_reason = f"{actual} gems vanished, expected {expected}"
            raise EmergencyStop(f"unexpected gem spend: {actual} (expected {expected}) — gems locked today")


# ──────────────────────────────────────────────────────────────────────────
# 3. Scarce resources
# ──────────────────────────────────────────────────────────────────────────
@dataclass
class ResourceRule:
    floor: int = 0
    daily_spend_max_pct: float | None = None
    allowed_for: list[str] | None = None   # None = anything


@dataclass
class ResourceBudget:
    rules: dict[str, ResourceRule]
    path: Path
    reset_hour: int = 0
    _data: dict = field(default_factory=dict)

    @classmethod
    def from_config(cls, cfg: dict, path: Path, reset_hour: int = 0) -> "ResourceBudget":
        rules = {name: ResourceRule(floor=int(r.get("floor", 0)),
                                    daily_spend_max_pct=r.get("daily_spend_max_pct"),
                                    allowed_for=r.get("allowed_for"))
                 for name, r in cfg.items()}
        b = cls(rules=rules, path=Path(path), reset_hour=reset_hour)
        try:
            b._data = read_json(b.path) or {}
        except DamagedFile:
            b._day()["locked"] = True   # today's spending is unknown: no daily share left until tomorrow
            b._save()
        return b

    def _day(self) -> dict:
        return self._data.setdefault(game_day(reset_hour=self.reset_hour), {"start": {}, "spent": {}})

    def _save(self) -> None:
        write_json(self.path, self._data)

    def observe(self, balances: dict[str, int | None]) -> None:
        """Remember the first balance seen each day (base for the daily % share)."""
        day = self._day()
        changed = False
        for name, value in balances.items():
            if value is not None and name not in day["start"]:
                day["start"][name] = int(value)
                changed = True
        if changed:
            self._save()

    def daily_allowance_left(self, name: str) -> int | None:
        rule = self.rules.get(name)
        if not rule or rule.daily_spend_max_pct is None:
            return None
        day = self._day()
        if day.get("locked"):
            return 0
        start = day["start"].get(name)
        if start is None:
            return 0   # never spend a % budget before we've seen the balance
        cap = int(start * rule.daily_spend_max_pct / 100)
        return max(0, cap - int(day["spent"].get(name, 0)))

    def check(self, costs: dict[str, int], balances: dict[str, int | None], purpose: str) -> None:
        for name, amount in costs.items():
            if amount <= 0:
                continue
            rule = self.rules.get(name)
            if rule is None:
                continue
            bal = balances.get(name)
            if bal is None:
                raise GuardViolation(f"can't read {name} balance — refusing to spend it blind")
            if rule.allowed_for is not None and purpose not in rule.allowed_for:
                raise GuardViolation(f"{name} may only be spent on {rule.allowed_for}, not '{purpose}'")
            if bal - amount < rule.floor:
                raise GuardViolation(f"{name} would drop to {bal - amount:,} (floor {rule.floor:,})")
            left = self.daily_allowance_left(name)
            if left is not None and amount > left:
                raise GuardViolation(f"{name} daily share used up ({left:,} left today)")

    def record(self, before: dict[str, int | None], after: dict[str, int | None]) -> dict[str, int]:
        spent = {}
        day = self._day()
        for name in self.rules:
            b, a = before.get(name), after.get(name)
            if b is not None and a is not None and b > a:
                spent[name] = b - a
                day["spent"][name] = int(day["spent"].get(name, 0)) + (b - a)
        if spent:
            self._save()
        return spent
