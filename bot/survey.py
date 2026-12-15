"""PD survey: the bot walks through your account pages and writes down what it sees.

Read-only by construction: a survey page may only tap buttons whose cost is `none`, every tap
still goes through the executor's money checks, and scrolling uses swipes (which press nothing).

Pages are listed in screens.yaml under `survey.pages`. The result is saved in data/survey/ and a
short fact sheet goes into the owner profile, so DeepSeek plans from the real state of the PD.

Schedule: once when the bot starts (in Ask/Auto mode), then 1-2 times a day at random moments
inside the active hours.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import random
import time
from pathlib import Path

from .executor import Step
from .guards import GuardViolation
from .store import JsonFile

log = logging.getLogger("survey")


def text_lines(boxes, row_px: int = 22) -> list[str]:
    """OCR boxes → reading-order lines ("Gas Gus | Lv 45 | ★4")."""
    rows: list[list] = []
    for b in sorted(boxes, key=lambda b: (b.box[1] + b.box[3]) / 2):
        if not b.text.strip():
            continue
        cy = (b.box[1] + b.box[3]) / 2
        if rows and abs(cy - rows[-1][0]) <= row_px:
            rows[-1][1].append(b)
        else:
            rows.append([cy, [b]])
    return [" | ".join(x.text.strip() for x in sorted(r[1], key=lambda x: x.box[0])) for r in rows]


class Surveyor:
    def __init__(self, screens: dict, executor, device, vision, out_dir: Path):
        self.cfg = screens.get("survey") or {}
        self.book = executor.book
        self.executor = executor
        self.device = device
        self.vision = vision
        self.out_dir = Path(out_dir)

    def pages(self) -> list[dict]:
        return list(self.cfg.get("pages") or [])

    def _open_steps(self, page: dict) -> list[Step]:
        steps = []
        for name in page.get("open", []):
            if str(name).startswith("wait:"):
                steps.append(Step("wait", name, seconds=float(str(name)[5:])))
                continue
            st = self.book._button(name)
            if st.cost != "none":
                raise GuardViolation(f"survey page '{page['name']}' may only use free buttons, "
                                     f"'{name}' is '{st.cost}'")
            steps.append(st)
        missing = self.book.uncalibrated(steps)
        if missing:
            raise GuardViolation(f"not calibrated yet: {', '.join(missing)}")
        return steps

    def _read(self) -> list[str]:
        img = self.device.screenshot()
        boxes = self.vision.read_screen(img)
        if self.executor.money.scan_texts([b.text for b in boxes]).dangerous:
            self.executor.clear_money_screens()
            boxes = self.vision.read_screen(self.device.screenshot())
        return text_lines(boxes)

    def _swipe(self):
        x1, y1, x2, y2 = self.cfg.get("swipe", [540, 1800, 540, 900])
        sx, sy = self.executor._scaled((x1, y1))
        ex, ey = self.executor._scaled((x2, y2))
        self.device.swipe(sx, sy, ex, ey)
        time.sleep(1.0)

    def read_page(self, page: dict) -> dict:
        steps = self._open_steps(page)            # validate before touching anything
        self.executor.clear_money_screens()
        lines: list[str] = []
        try:
            self.executor.tap_steps(steps)
            time.sleep(float(page.get("settle_seconds", 2)))
            for i in range(int(page.get("swipes", 0)) + 1):
                if i:
                    self._swipe()
                new = [line for line in self._read() if line not in lines]
                if i and not new:
                    break                              # end of the list
                lines += new
        finally:                                       # always return to the PD, even after a refusal
            for _ in range(int(page.get("backs", 1))):
                self.device.back()
        return {"label": page.get("label", page["name"]), "lines": lines}

    def run(self) -> dict:
        result = {"t": dt.datetime.now().isoformat(timespec="seconds"), "pages": {}}
        for page in self.pages():
            try:
                result["pages"][page["name"]] = self.read_page(page)
            except GuardViolation as e:
                result["pages"][page["name"]] = {"label": page.get("label", page["name"]), "error": str(e)}
                log.warning("survey page %s skipped: %s", page["name"], e)
        self._save(result)
        return result

    def _save(self, result: dict) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        stamp = result["t"].replace(":", "").replace("-", "")
        for name in (f"survey_{stamp}.json", "latest.json"):
            (self.out_dir / name).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        old = sorted(self.out_dir.glob("survey_*.json"))[:-int(self.cfg.get("keep", 30))]
        for p in old:
            p.unlink()


def raw_digest(result: dict, max_chars: int = 3500) -> str:
    """Offline fallback: the screen text itself, trimmed evenly per page."""
    pages = result.get("pages", {})
    per = max(300, max_chars // max(1, len(pages)))
    parts = []
    for name, p in pages.items():
        body = p.get("error") and f"(not read: {p['error']})" or "\n".join(p.get("lines", []))
        parts.append(f"### {p.get('label', name)}\n{body[:per]}")
    return "\n".join(parts)[:max_chars]


class SurveySchedule:
    """On start, then N random times (N from survey.times_per_day) in each active-hours window."""

    def __init__(self, settings: dict, path: Path):
        self.settings = settings
        self.file = JsonFile(path, {"window": None, "planned": [], "last": 0})
        self.start_pending = bool(self._cfg().get("on_start", True))

    def _cfg(self) -> dict:
        return self.settings.get("survey") or {}

    def enabled(self) -> bool:
        return bool(self._cfg().get("enabled", True))

    def _window(self, now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
        start, end = self.settings.get("behaviour", {}).get("active_hours", [0, 24])
        day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if start == end or (start, end) == (0, 24):
            return day, day + dt.timedelta(days=1)
        if start < end:
            ws, we = day + dt.timedelta(hours=start), day + dt.timedelta(hours=end)
            if now >= we:
                ws, we = ws + dt.timedelta(days=1), we + dt.timedelta(days=1)
            return ws, we
        ws = day + dt.timedelta(hours=start)               # window crosses midnight
        we = day + dt.timedelta(days=1, hours=end)
        if now < day + dt.timedelta(hours=end):            # early morning: yesterday's window
            ws, we = ws - dt.timedelta(days=1), we - dt.timedelta(days=1)
        return ws, we

    def _plan(self, now: dt.datetime, ws: dt.datetime, we: dt.datetime, last: float) -> list[float]:
        lo, hi = self._cfg().get("times_per_day", [1, 2])
        gap = float(self._cfg().get("min_gap_hours", 4)) * 3600
        n = random.randint(int(lo), int(hi))
        a, b = max(now, ws).timestamp(), we.timestamp()
        picks: list[float] = []
        for _ in range(200):
            if len(picks) >= n or b - a < 60:
                break
            t = random.uniform(a, b)
            if all(abs(t - p) >= gap for p in picks + [last]):
                picks.append(t)
        return sorted(picks)

    def next_times(self) -> list[float]:
        return list(self.file.load().get("planned", []))

    def due(self, now: float | None = None) -> bool:
        if not self.enabled():
            return False
        now_ts = now or time.time()
        if self.start_pending:
            return True
        st = self.file.load()
        ws, we = self._window(dt.datetime.fromtimestamp(now_ts))
        key = ws.isoformat()
        if st.get("window") != key:
            st = {"window": key, "planned": self._plan(dt.datetime.fromtimestamp(now_ts), ws, we,
                                                       float(st.get("last", 0))),
                  "last": st.get("last", 0)}
            self.file.save(st)
        return any(t <= now_ts for t in st["planned"])

    def mark_done(self, now: float | None = None) -> None:
        now_ts = now or time.time()
        self.start_pending = False
        st = self.file.load()
        st["planned"] = [t for t in st.get("planned", []) if t > now_ts]
        st["last"] = now_ts
        self.file.save(st)
