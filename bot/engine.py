"""The engine: one background loop that owns the phone.

Autopilot modes (switch live from the dashboard):
  off  — the bot only runs what you send it
  ask  — chores run by themselves; every AI move waits for your Approve
  auto — chores + AI moves run by themselves (gem spends and over-cap fights still ask)

Priority each tick:  your commands  →  chores  →  a DeepSeek plan every N seconds
"""
from __future__ import annotations

import collections
import datetime as dt
import logging
import queue
import random
import re
import threading
import time
import uuid

import yaml

from . import CONFIG_DIR, DATA_DIR, STOP_FILE
from .brain import DeepSeekBrain
from .config import editable_view, load_settings, save_override
from .executor import Executor, RoutineBook
from .guards import EmergencyStop, GemLedger, GuardViolation, MoneyGuard, ResourceBudget
from .rules import RulesEngine
from .store import History, Profile, Questions
from .survey import Surveyor, SurveySchedule, raw_digest

log = logging.getLogger("engine")


def pretty(routine: str, params: dict | None) -> str:
    """'attack_crime_boss', {'level': 5} -> 'attack crime boss · level 5'"""
    p = params or {}
    bits = [f"{v} {k}" if k == "squad" else f"level {v}" if k == "level" else str(v) for k, v in p.items()]
    return routine.replace("_", " ") + (" · " + ", ".join(bits) if bits else "")


def load_yaml(name: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8"))


class Engine:
    def __init__(self, settings: dict | None = None, screens: dict | None = None,
                 device=None, vision=None, data_dir=DATA_DIR):
        self.settings = settings or load_settings()
        if screens is None:
            from .screens import load_screens
            screens = load_screens()
        self.screens = screens
        self.data_dir = data_dir
        self.pkg = self.settings["game"]["package"]
        reset = int(self.settings["limits"].get("day_resets_at_hour", 0))

        self.device = device
        if vision is None:
            from .vision import Vision
            vision = Vision(self.screens)
        self.vision = vision

        self.book = RoutineBook(self.screens)
        self.money = MoneyGuard(self.pkg)
        self.gems = GemLedger(data_dir / "gem_ledger.json", self.settings["limits"]["gems_per_day"], reset)
        self.budget = ResourceBudget.from_config(self.settings["resources"], data_dir / "resource_budget.json", reset)
        self.executor = Executor(self.device, self.vision, self.book, self.money, self.gems, self.budget,
                                 self.pkg, dry_run=True)
        self.rules = RulesEngine(self.settings)
        self.brain = DeepSeekBrain(self.settings, self.book.describe())
        self.profile = Profile(data_dir / "profile.json")
        self.questions = Questions(data_dir / "questions.json", self.profile)
        self.history = History(data_dir / "history.jsonl")
        self.survey_schedule = SurveySchedule(self.settings, data_dir / "survey_schedule.json")

        self.commands: queue.Queue = queue.Queue()
        self.pending: dict[str, dict] = {}
        self.events = collections.deque(maxlen=300)
        self.chat = collections.deque(maxlen=80)
        self.paused_reason: str | None = None
        self.resources: dict = {}
        self.screen = "unknown"
        self.last_think = 0.0
        self.session_end = time.time() + self.settings["behaviour"].get("session_minutes", 45) * 60
        self.resting_until = 0.0
        self.unknown_streak = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._apply_dry_run(bool(self.settings["behaviour"].get("dry_run", True)))

    # ── settings ─────────────────────────────────────────────────────────
    @property
    def mode(self) -> str:
        return str(self.settings["behaviour"].get("autopilot_mode", "off")).lower()

    @property
    def dry_run(self) -> bool:
        return self.executor.dry_run

    def _apply_dry_run(self, dry: bool) -> None:
        if not dry and self.device is None:
            from .adb import ADBDevice
            beh = self.settings["behaviour"]
            self.device = ADBDevice(self.settings["game"].get("device_serial"),
                                    beh.get("tap_jitter_px", 6), tuple(beh.get("delay_seconds", [0.6, 1.8])))
            self.executor.device = self.device
        if self.executor.dry_run and not dry and hasattr(self, "survey_schedule"):
            self.survey_schedule.start_pending = True     # going LIVE: read the PD first
        self.executor.dry_run = dry

    def update_setting(self, key: str, value) -> object:
        clean = save_override(key, value, self.settings, self.data_dir / "overrides.json")
        # apply live
        if key == "behaviour.dry_run":
            self._apply_dry_run(clean)
        elif key == "limits.gems_per_day":
            self.gems.cap = clean
        elif key.startswith("resources."):
            _, res, field_ = key.split(".")
            rule = self.budget.rules.get(res)
            if rule:
                setattr(rule, field_, clean)
        elif key == "behaviour.autopilot_mode" and clean != "off":
            self.paused_reason = None
        self.event("info", f"setting {key} → {clean}")
        return clean

    def settings_view(self) -> dict:
        return editable_view(self.settings)

    # ── feed ─────────────────────────────────────────────────────────────
    def event(self, kind: str, text: str, **extra) -> None:
        e = {"t": dt.datetime.now().strftime("%H:%M:%S"), "kind": kind, "text": text, **extra}
        self.events.append(e)
        getattr(log, "warning" if kind in ("guard", "error") else "info")("[%s] %s", kind, text)

    def status(self) -> dict:
        return {
            "mode": self.mode,
            "dry_run": self.dry_run,
            "paused_reason": self.paused_reason,
            "resting": self.resting_until > time.time(),
            "resources": self.resources,
            "screen": self.screen,
            "gems": {"spent_today": self.gems.spent_today(), "cap": self.gems.cap, "left": self.gems.remaining()},
            "scarce_left_today": {r: self.budget.daily_allowance_left(r) for r in ("electricity", "gas")},
            "deepseek_online": self.brain.online,
            "device": bool(self.device),
            "pending": [{k: v for k, v in p.items() if k != "action"} for p in self.pending.values()],
            "open_questions": len(self.questions.open()),
            "routines": self.book.describe(),
            "survey": {"last": (self.profile.get().get("survey") or {}).get("t"),
                       "next": [dt.datetime.fromtimestamp(t).strftime("%a %H:%M")
                                for t in self.survey_schedule.next_times()]},
            "caps": {"criminal": self.settings["combat"]["criminal_max_level"],
                     "boss": self.settings["combat"]["crime_boss_max_level"]},
        }

    # ── commands from the dashboard ──────────────────────────────────────
    def submit_request(self, text: str) -> None:
        self.commands.put({"type": "request", "text": text})
        self.event("you", text)

    def submit_routine(self, routine: str, params: dict | None = None, label: str | None = None) -> None:
        self.commands.put({"type": "run", "action": {"routine": routine, "params": params or {},
                                                      "est_costs": {}, "est_gems": 0, "why": label or "owner"}})
        self.event("you", label or pretty(routine, params))

    def submit_chat(self, text: str) -> None:
        self.commands.put({"type": "chat", "text": text})
        self.event("you", f"chat → {text}")

    def approve(self, pid: str, yes: bool) -> None:
        item = self.pending.pop(pid, None)
        if item and yes:
            self.commands.put({"type": "run", "action": item["action"], "approved": True,
                               "source": item["source"]})
            self.event("you", f"approved: {item['summary']}")
        elif item:
            self.event("you", f"rejected: {item['summary']}")
            self.history.add(kind="rejected", routine=item["action"].get("routine"),
                             params=item["action"].get("params"), why=item.get("why"))

    def set_mode(self, mode: str) -> None:
        self.update_setting("behaviour.autopilot_mode", mode)

    # ── lifecycle ────────────────────────────────────────────────────────
    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="engine", daemon=True)
        self._thread.start()
        self.event("info", f"engine started — {'DRY-RUN (no taps)' if self.dry_run else 'LIVE'}, mode {self.mode}")

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            if STOP_FILE.exists() and self.mode != "off":
                self.update_setting("behaviour.autopilot_mode", "off")
                self.paused_reason = "STOP file present"
            if not self.step():
                time.sleep(5)
            time.sleep(1)

    def step(self) -> bool:
        """One tick with all safety handling. Returns False after an error."""
        try:
            self._tick()
            return True
        except EmergencyStop as e:
            self._emergency(str(e))
            return False
        except Exception as e:
            self.event("error", f"{type(e).__name__}: {e}")
            return False

    def _emergency(self, why: str) -> None:
        self.update_setting("behaviour.autopilot_mode", "off")   # persisted: stays off after restart
        self.paused_reason = why
        self.event("guard", f"EMERGENCY STOP: {why}")
        self.history.add(kind="emergency", text=why)
        self.questions.ask(f"I stopped because: {why}. Check the phone, then switch Autopilot back on.",
                           context="emergency")

    # ── one tick ─────────────────────────────────────────────────────────
    def _tick(self) -> None:
        try:
            cmd = self.commands.get_nowait()
        except queue.Empty:
            cmd = None
        if cmd:
            self._ensure_game()
            self._refresh_state()
            if cmd["type"] == "request":
                self._handle_request(cmd["text"])
            elif cmd["type"] == "chat":
                self._send_chat(cmd["text"])
            elif cmd["type"] == "chat_read":
                self._read_chat()
            elif cmd["type"] == "survey":
                self._survey()
            else:
                self._execute(cmd["action"], source=cmd.get("source", "owner"),
                              approved=cmd.get("approved", False))
            return

        if self.mode == "off" or self.paused_reason or not self.rules.in_active_hours():
            return
        now = time.time()
        if now < self.resting_until:
            return
        if now > self.session_end:
            beh = self.settings["behaviour"]
            rest = random.uniform(*beh.get("rest_minutes", [20, 60])) * 60
            self.resting_until = now + rest
            self.session_end = self.resting_until + beh.get("session_minutes", 45) * 60
            self.event("info", f"resting {rest / 60:.0f} min between sessions")
            return

        self._ensure_game()
        self._refresh_state()

        if not self.dry_run and self.survey_schedule.due(now):        # first thing after start, then 1-2× a day
            self._survey()
            return

        for routine in self.rules.due_chores(self.book.names()):
            self.rules.mark_ran(routine)
            if routine == "read_alliance_chat":
                self._read_chat()
            else:
                self._execute({"routine": routine, "params": {}, "why": "chore"}, source="rules")
            return

        if now - self.last_think >= self.settings["deepseek"].get("think_every_seconds", 180) and self.brain.online:
            self.last_think = now
            plan = self.brain.plan(self._state_dict(), self.history.recent(), self._scarce_left(),
                                   self.gems.remaining(), self.profile.as_prompt())
            self._apply_plan(plan, source="ai")

    def _ensure_game(self) -> None:
        if self.device is None or self.dry_run:
            return
        if self.device.foreground_package() != self.pkg:
            self.event("info", "opening Police Chief")
            self.device.wake()
            self.device.launch(self.pkg)

    def _refresh_state(self) -> None:
        if self.device is None or self.dry_run:
            return
        img = self.device.screenshot()
        self.resources = self.vision.read_resources(img)
        self.screen = self.vision.identify(self.vision.read_screen(img))
        self.budget.observe(self.resources)
        if self.screen == "unknown":
            self.unknown_streak += 1
            if self.unknown_streak >= self.settings["behaviour"].get("max_unknown_screens", 5):
                self.device.back()
                self.unknown_streak = 0
        else:
            self.unknown_streak = 0

    def _state_dict(self) -> dict:
        return {"resources": self.resources, "screen": self.screen,
                "combat_caps": self.settings["combat"],
                "recent_alliance_chat": [c["text"] for c in list(self.chat)[-10:]]}

    def _scarce_left(self) -> dict:
        return {r: self.budget.daily_allowance_left(r) for r in ("electricity", "gas")}

    # ── PD survey ────────────────────────────────────────────────────────
    def submit_survey(self) -> None:
        self.commands.put({"type": "survey"})
        self.event("you", "survey my PD")

    def _survey(self) -> None:
        if self.device is None or self.dry_run:
            self.event("info", "PD survey needs LIVE mode (it taps to open each page)")
            return
        self.survey_schedule.mark_done()
        self.event("info", "surveying the PD: profile, resources, heroes, bootcamp, troops, Sapphire Bay, alliance")
        result = Surveyor(self.screens, self.executor, self.device, self.vision, self.data_dir / "survey").run()
        pages = result["pages"]
        read = [n for n, p in pages.items() if p.get("lines")]
        skipped = [n for n, p in pages.items() if p.get("error")]
        if read:
            summary = self.brain.summarize_survey(raw_digest(result))
            self.profile.set_survey(result["t"], summary)
        self.history.add(kind="survey", pages_read=read, pages_skipped=skipped)
        self.event("done", f"PD survey: read {len(read)} page(s)"
                           + (f", skipped {', '.join(skipped)} (calibrate them)" if skipped else ""))

    # ── alliance chat ────────────────────────────────────────────────────
    def _read_chat(self) -> None:
        if self.device is None or self.dry_run:
            self.event("info", "chat reading needs LIVE mode")
            return
        self.executor.run("read_alliance_chat")
        img = self.device.screenshot()
        x1, y1, x2, y2 = self.vision._scale_region(self.screens.get("chat_region", [0, 0, 1, 1]), img)
        lines = [b.text for b in self.vision.ocr.read(img[y1:y2, x1:x2]) if b.text.strip()]
        known = {c["text"] for c in self.chat}
        new = [line for line in lines if line not in known]
        for line in new:
            self.chat.append({"t": dt.datetime.now().strftime("%H:%M"), "text": line})
        if new:
            self.event("chat", f"{len(new)} new alliance chat line(s)")
        self.device.back()

    def _send_chat(self, text: str) -> None:
        """Owner-only: types exactly what you wrote. The AI never calls this."""
        if self.device is None or self.dry_run:
            self.event("info", f"[dry-run] would send to alliance chat: {text}")
            return
        self.executor.run("read_alliance_chat")
        x, y = self.executor._scaled(tuple(self.screens["buttons"]["chat_input"]["xy"]))
        self.device.tap(x, y)
        self.device.type_text(text)
        x, y = self.executor._scaled(tuple(self.screens["buttons"]["chat_send"]["xy"]))
        self.device.tap(x, y)
        self.chat.append({"t": dt.datetime.now().strftime("%H:%M"), "text": f"(you) {text}"})
        self.event("done", "sent to alliance chat")
        self.device.back()

    # ── requests & plans ─────────────────────────────────────────────────
    def _handle_request(self, text: str) -> None:
        if re.search(r"\bsurvey\b|\b(scan|check|read|look at)\b.*\b(my )?(pd|account)\b", text.lower()):
            self._survey()
            return
        plan = self.brain.translate(text, self._state_dict(), self.history.recent(), self._scarce_left(),
                                    self.gems.remaining(), self.profile.as_prompt())
        self._apply_plan(plan, source="owner")

    def _apply_plan(self, plan: dict, source: str) -> None:
        if plan.get("reply"):
            self.event("bot", plan["reply"])
        if plan.get("question"):
            q = self.questions.ask(plan["question"], context=source)
            self.event("question", q["text"], qid=q["id"])
        max_n = int(self.settings["deepseek"].get("max_actions_per_plan", 5))
        for action in plan.get("actions", [])[:max_n]:
            if not self._execute(action, source=source):
                break

    def _execute(self, action: dict, source: str, approved: bool = False) -> bool:
        name = action.get("routine", "?")
        summary = pretty(name, action.get("params"))
        try:
            spec = self.book.spec(name)
            purpose = spec.get("purpose", "free")
            action["params"] = self.book.validate_params(name, action.get("params"))
            verdict = self.rules.review(action, purpose, self.resources, source)
            if not verdict.ok:
                raise GuardViolation(verdict.reason)
            if verdict.needs_approval and not approved:
                pid = uuid.uuid4().hex[:8]
                self.pending[pid] = {"id": pid, "action": action, "summary": summary, "source": source,
                                     "reason": verdict.reason, "gems": int(action.get("est_gems", 0) or 0),
                                     "why": action.get("why", "")}
                self.event("confirm", f"needs your OK: {summary} — {verdict.reason}", pid=pid)
                return False
            result = self.executor.run(name, action["params"], purpose=purpose,
                                       est_costs=action.get("est_costs"),
                                       est_gems=int(action.get("est_gems", 0) or 0))
            self.event("done", result.message)
            self.history.add(kind="action", source=source, routine=name, params=action["params"],
                             why=action.get("why"), ok=True, spent=result.spent)
            return True
        except EmergencyStop:
            raise
        except GuardViolation as e:
            self.event("guard", f"blocked {summary}: {e}")
            self.history.add(kind="blocked", source=source, routine=name, params=action.get("params"),
                             reason=str(e))
            return False
