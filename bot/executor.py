"""Turns a routine name + params into guarded taps.

Every single tap goes through the same gate:
  screenshot → OCR → "is there a price / billing text?" → "is my tap on a price?" →
  tap → "did a payment app open?" → back out and emergency-stop if so.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from .guards import EmergencyStop, GemLedger, GuardViolation, MoneyGuard, ResourceBudget

log = logging.getLogger("executor")


@dataclass
class Step:
    kind: str                 # "tap" | "wait"
    name: str = ""
    xy: tuple[int, int] = (0, 0)
    cost: str = "none"
    seconds: float = 0


@dataclass
class ActionResult:
    ok: bool
    message: str
    spent: dict = field(default_factory=dict)
    steps: list[str] = field(default_factory=list)


class RoutineBook:
    """Reads routines from screens.yaml and compiles them into concrete steps."""

    def __init__(self, screens_cfg: dict):
        self.cfg = screens_cfg
        self.buttons = screens_cfg.get("buttons", {})
        self.routines = screens_cfg.get("routines", {})
        self.calibrated = set(screens_cfg.get("_calibrated", []))

    def uncalibrated(self, steps: list["Step"]) -> list[str]:
        return sorted({s.name for s in steps
                       if s.kind == "tap" and s.name != "back" and s.name not in self.calibrated})

    def names(self) -> list[str]:
        return list(self.routines)

    def spec(self, name: str) -> dict:
        r = self.routines.get(name)
        if r is None:
            raise GuardViolation(f"unknown routine '{name}'")
        return r if isinstance(r, dict) else {"steps": r, "purpose": "free"}

    def describe(self) -> list[dict]:
        out = []
        for name in self.routines:
            s = self.spec(name)
            out.append({"name": name, "params": s.get("params", {}), "purpose": s.get("purpose", "free")})
        return out

    def validate_params(self, name: str, params: dict | None) -> dict:
        params = dict(params or {})
        allowed = self.spec(name).get("params", {})
        for key in params:
            if key not in allowed:
                raise GuardViolation(f"routine '{name}' has no parameter '{key}'")
        for key, rule in allowed.items():
            if isinstance(rule, dict):          # optional param with a default
                if key not in params or params[key] in (None, ""):
                    params[key] = rule.get("default")
                rule = rule.get("values", [])
            if key not in params:
                raise GuardViolation(f"routine '{name}' needs parameter '{key}'")
            val = params[key]
            if isinstance(rule, list) and len(rule) == 2 and all(isinstance(v, int) for v in rule):
                try:
                    val = int(val)
                except (TypeError, ValueError):
                    raise GuardViolation(f"'{key}' must be a number") from None
                if not rule[0] <= val <= rule[1]:
                    raise GuardViolation(f"'{key}'={val} outside allowed range {rule}")
            elif isinstance(rule, list):
                val = str(val).lower()
                if val not in rule:
                    raise GuardViolation(f"'{key}'={val} not one of {rule}")
            params[key] = val
        return params

    def _button(self, dotted: str) -> Step:
        node = self.cfg if "." in dotted else self.buttons
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                raise GuardViolation(f"button '{dotted}' is not calibrated in screens.yaml")
            node = node[part]
        return Step("tap", dotted, tuple(node["xy"]), node.get("cost", "none"))

    def compile(self, name: str, params: dict | None = None) -> list[Step]:
        params = self.validate_params(name, params)
        steps: list[Step] = []
        for raw in self.spec(name)["steps"]:
            token = str(raw).format(**params)
            if token.startswith("wait:"):
                steps.append(Step("wait", token, seconds=float(token[5:])))
            elif token.startswith("pick:"):
                steps.append(self._button(token[5:]))
            elif token.startswith("level:"):
                level = int(token[6:])
                resets = int(self.cfg.get("level_slider_reset_taps", 12))
                steps += [self._button("level_minus") for _ in range(resets)]
                steps += [self._button("level_plus") for _ in range(level - 1)]
            else:
                steps.append(self._button(token))
        return steps


class Executor:
    def __init__(self, device, vision, book: RoutineBook, money: MoneyGuard,
                 gems: GemLedger, budget: ResourceBudget, game_package: str,
                 dry_run: bool = True):
        self.device = device
        self.vision = vision
        self.book = book
        self.money = money
        self.gems = gems
        self.budget = budget
        self.pkg = game_package
        self.dry_run = dry_run
        self._scale = None

    # ── helpers ──────────────────────────────────────────────────────────
    def _scaled(self, xy: tuple[int, int]) -> tuple[int, int]:
        if self._scale is None:
            ref_w, ref_h = self.book.cfg.get("resolution", [1080, 2400])
            w, h = self.device.screen_size()
            self._scale = (w / ref_w, h / ref_h)
        return int(xy[0] * self._scale[0]), int(xy[1] * self._scale[1])

    def balances(self) -> dict[str, int | None]:
        if self.device is None:
            return {}
        return self.vision.read_resources(self.device.screenshot())

    def clear_money_screens(self, attempts: int = 3) -> None:
        """Dismiss pack/offer pop-ups. Raises if one won't go away."""
        for _ in range(attempts):
            boxes = self.vision.read_screen(self.device.screenshot())
            verdict = self.money.scan_texts([b.text for b in boxes])
            if not verdict.dangerous:
                return
            log.warning("money screen detected (%s) — backing out", verdict.reason)
            self.device.back()
            time.sleep(1.0)
        raise GuardViolation("an offer/payment screen keeps coming back — stopping this action")

    def _after_tap_check(self) -> None:
        fg = self.device.foreground_package()
        verdict = self.money.check_foreground(fg)
        if verdict.dangerous:
            for _ in range(3):
                self.device.back()
                time.sleep(0.8)
            raise EmergencyStop(f"payment screen opened ({verdict.reason}) — backed out, bot paused")

    def tap_steps(self, steps: list[Step]) -> None:
        """Every tap: offer on screen? → back out; tap lands on a price? → refuse; payment app? → stop."""
        for step in steps:
            if step.kind == "wait":
                time.sleep(step.seconds)
                continue
            if step.name == "back":          # Android back key, no coordinates needed
                self.device.back()
                continue
            x, y = self._scaled(step.xy)
            boxes = self.vision.read_screen(self.device.screenshot())
            screen_v = self.money.scan_texts([b.text for b in boxes])
            if screen_v.dangerous:
                self.clear_money_screens()
                boxes = self.vision.read_screen(self.device.screenshot())
            tap_v = self.money.tap_is_on_price([(b.text, b.box) for b in boxes], x, y)
            if tap_v.dangerous:
                raise GuardViolation(f"refused tap on '{step.name}': {tap_v.reason}")
            self.device.tap(x, y)
            self._after_tap_check()

    # ── main entry ───────────────────────────────────────────────────────
    def run(self, name: str, params: dict | None = None, *, purpose: str | None = None,
            est_costs: dict[str, int] | None = None, est_gems: int = 0) -> ActionResult:
        spec = self.book.spec(name)
        purpose = purpose or spec.get("purpose", "free")
        steps = self.book.compile(name, params)
        labels = [s.name for s in steps]
        est_costs = {k: int(v) for k, v in (est_costs or {}).items() if v}

        # Static checks — before touching the phone
        danger = [s.name for s in steps if s.cost == "DANGER"]
        if danger:
            raise GuardViolation(f"routine touches forbidden buttons: {danger}")
        uses_gems = any(s.cost == "gems" for s in steps)
        if uses_gems and est_gems <= 0:
            raise GuardViolation("routine can spend gems but no gem estimate was given")
        if not uses_gems and est_gems > 0:
            est_gems = 0
        self.gems.require(est_gems)

        if self.dry_run or self.device is None:
            balances = self._dry_balances(est_costs)
            if all(v is not None for v in balances.values()):
                self.budget.check(est_costs, balances, purpose)
            else:   # no phone to read balances: at least check what the spend is for
                for res, amount in est_costs.items():
                    rule = self.budget.rules.get(res)
                    if amount and rule and rule.allowed_for is not None and purpose not in rule.allowed_for:
                        raise GuardViolation(f"{res} may only be spent on {rule.allowed_for}, not '{purpose}'")
            p = ", ".join(f"{k}={v}" for k, v in self.book.validate_params(name, params).items())
            return ActionResult(True, f"[dry-run] would run {name.replace('_', ' ')}"
                                      f"{' (' + p + ')' if p else ''} — {len(labels)} taps", steps=labels)

        missing = self.book.uncalibrated(steps)
        if missing:
            raise GuardViolation(f"not calibrated yet: {', '.join(missing)} — run tools/calibrate")

        self.clear_money_screens()
        img = self.device.screenshot()
        before = self.vision.read_resources(img)
        self.budget.observe(before)
        self.budget.check(est_costs, before, purpose)

        self.tap_steps(steps)

        after = self.vision.read_resources(self.device.screenshot())
        spent = self.budget.record(before, after)
        self.gems.reconcile(before.get("gems"), after.get("gems"), est_gems, note=name)
        p = ", ".join(f"{k}={v}" for k, v in self.book.validate_params(name, params).items())
        return ActionResult(True, f"done: {name.replace('_', ' ')}{' (' + p + ')' if p else ''}",
                            spent=spent, steps=labels)

    def _dry_balances(self, est_costs):
        # In dry-run without a phone, assume the last known balances from the budget file
        start = self.budget._day()["start"]
        return {k: start.get(k) for k in est_costs}
