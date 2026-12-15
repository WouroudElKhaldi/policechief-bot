"""The rules engine: cheap, deterministic, always on.

  1. Schedules free chores on cooldowns (settings.chores), so DeepSeek only gets real decisions.
  2. Reviews every action before the executor's hard guards see it:
       - BLOCK  → never allowed (PvP when off, levels beyond the game's range, missing estimates)
       - ASK    → allowed only after the owner approves on the dashboard
       - OK     → run it
"""
from __future__ import annotations

import datetime as dt
import time
from dataclasses import dataclass, field

SCARCE = ("electricity", "gas")
SCARCE_PURPOSES = ("chiefs_office", "chiefs_office_prereq", "production_building",
                   "production_research", "research", "training")


@dataclass
class Verdict:
    ok: bool
    reason: str = ""
    needs_approval: bool = False


@dataclass
class RulesEngine:
    settings: dict
    last_run: dict[str, float] = field(default_factory=dict)

    # ── chores ───────────────────────────────────────────────────────────
    def due_chores(self, available: list[str], now: float | None = None) -> list[str]:
        now = now or time.time()
        due = []
        for name, c in (self.settings.get("chores") or {}).items():
            if not c.get("enabled") or name not in available:
                continue
            if now - self.last_run.get(name, 0) >= float(c.get("every_minutes", 60)) * 60:
                due.append(name)
        return due

    def mark_ran(self, routine: str, now: float | None = None) -> None:
        self.last_run[routine] = now or time.time()

    def in_active_hours(self, now: dt.datetime | None = None) -> bool:
        start, end = self.settings.get("behaviour", {}).get("active_hours", [0, 24])
        h = (now or dt.datetime.now()).hour
        if start == end or (start, end) == (0, 24):
            return True
        return start <= h < end if start < end else (h >= start or h < end)

    # ── review ───────────────────────────────────────────────────────────
    def review(self, action: dict, purpose: str, balances: dict, source: str) -> Verdict:
        """source: 'owner' (you, from the dashboard), 'ai' (DeepSeek), 'rules' (chores)."""
        routine = action.get("routine", "")
        params = action.get("params") or {}
        est = {k: int(v or 0) for k, v in (action.get("est_costs") or {}).items()}
        est_gems = int(action.get("est_gems", 0) or 0)
        limits = self.settings.get("limits", {})
        combat = self.settings.get("combat", {})

        # ── always blocked ──
        if ("player" in routine or routine.startswith("attack_pd")) and not limits.get("allow_pvp", False):
            return Verdict(False, "attacking other players is turned off")
        if routine in ("gather", "attack_criminal", "attack_crime_boss") and balances \
                and "gas" in balances and balances["gas"] is None:
            return Verdict(False, "can't read gas — not sending a march blind")
        if source == "ai" and purpose in SCARCE_PURPOSES and not any(r in est for r in SCARCE):
            return Verdict(False, f"AI must estimate electricity/gas cost for '{routine}'")
        if source == "ai" and est_gems > 0 and purpose != "chiefs_office":
            return Verdict(False, "AI may only spend gems on Chief's Office speed-ups")

        # ── level caps ──
        level = int(params.get("level", 0) or 0)
        cap = None
        if routine == "attack_criminal":
            cap = int(combat.get("criminal_max_level", 19))
        elif routine == "attack_crime_boss":
            cap = int(combat.get("crime_boss_max_level", 3))
        if cap is not None and level > cap:
            if source == "owner":
                return Verdict(True, f"level {level} is above your cap ({cap}) — confirm?", needs_approval=True)
            return Verdict(False, f"level {level} is above the cap ({cap})")

        # ── owner approval ──
        if est_gems > 0:
            return Verdict(True, f"spends {est_gems} gems", needs_approval=True)
        mode = str(self.settings.get("behaviour", {}).get("autopilot_mode", "off")).lower()
        if source == "ai" and mode == "ask":
            return Verdict(True, "Ask-me mode", needs_approval=True)
        return Verdict(True)
