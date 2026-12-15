"""Thin ADB wrapper: screenshots, human-like taps, foreground app, launch."""
from __future__ import annotations

import random
import re
import shutil
import subprocess
import time

import numpy as np


class ADBError(RuntimeError):
    pass


class ADBDevice:
    def __init__(self, serial: str | None = None, jitter_px: int = 6,
                 delay_range: tuple[float, float] = (0.6, 1.8)):
        if shutil.which("adb") is None:
            raise ADBError("adb not found. Install Android platform-tools and add it to PATH.")
        self.serial = serial
        self.jitter = jitter_px
        self.delay_range = delay_range

    # ── plumbing ──────────────────────────────────────────────────────────
    def _cmd(self, *args: str) -> list[str]:
        base = ["adb"] + (["-s", self.serial] if self.serial else [])
        return base + list(args)

    def _run(self, *args: str, timeout: float = 15, binary: bool = False):
        proc = subprocess.run(self._cmd(*args), capture_output=True, timeout=timeout)
        if proc.returncode != 0:
            raise ADBError(proc.stderr.decode(errors="ignore").strip() or f"adb {' '.join(args)} failed")
        return proc.stdout if binary else proc.stdout.decode(errors="ignore")

    def shell(self, command: str, timeout: float = 15) -> str:
        return self._run("shell", command, timeout=timeout)

    # ── device info ───────────────────────────────────────────────────────
    def connected(self) -> bool:
        try:
            out = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=10).stdout
        except Exception:
            return False
        lines = [line for line in out.splitlines()[1:] if line.strip().endswith("device")]
        if self.serial:
            return any(line.startswith(self.serial) for line in lines)
        return len(lines) == 1

    def screen_size(self) -> tuple[int, int]:
        m = re.search(r"(\d+)x(\d+)", self.shell("wm size"))
        if not m:
            raise ADBError("could not read screen size")
        return int(m.group(1)), int(m.group(2))

    def foreground_package(self) -> str | None:
        out = self.shell("dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity'")
        m = re.search(r"u0 ([\w.]+)/", out)
        if m:
            return m.group(1)
        out = self.shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'")
        m = re.search(r"([\w.]+)/[\w.$]+", out)
        return m.group(1) if m else None

    def screen_on(self) -> bool:
        out = self.shell("dumpsys power | grep -E 'mWakefulness|Display Power'")
        return "Awake" in out or "state=ON" in out

    # ── actions ───────────────────────────────────────────────────────────
    def screenshot(self) -> np.ndarray:
        import cv2
        png = self._run("exec-out", "screencap", "-p", binary=True, timeout=20)
        img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ADBError("screenshot decode failed")
        return img

    def tap(self, x: int, y: int) -> tuple[int, int]:
        jx = int(x + random.gauss(0, self.jitter / 2))
        jy = int(y + random.gauss(0, self.jitter / 2))
        self.shell(f"input tap {jx} {jy}")
        self.pause()
        return jx, jy

    def type_text(self, text: str) -> None:
        """Type into the focused field. adb only handles plain ASCII reliably."""
        safe = "".join(c for c in text if 32 <= ord(c) < 127)
        safe = safe.replace("\\", "").replace("'", "").replace('"', "")
        escaped = safe.replace(" ", "%s")
        for ch in "&|;<>()$`*?#!":
            escaped = escaped.replace(ch, "\\" + ch)
        self.shell(f"input text {escaped}")
        self.pause()

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 600) -> None:
        """Scroll a list (read-only: a swipe never presses a button)."""
        self.shell(f"input swipe {x1} {y1} {x2} {y2} {ms}")
        self.pause()

    def back(self) -> None:
        self.shell("input keyevent KEYCODE_BACK")
        self.pause()

    def home(self) -> None:
        self.shell("input keyevent KEYCODE_HOME")

    def wake(self) -> None:
        self.shell("input keyevent KEYCODE_WAKEUP")

    def launch(self, package: str) -> None:
        self.shell(f"monkey -p {package} -c android.intent.category.LAUNCHER 1")
        time.sleep(8)

    def force_stop(self, package: str) -> None:
        self.shell(f"am force-stop {package}")

    def pause(self, scale: float = 1.0) -> None:
        lo, hi = self.delay_range
        time.sleep(random.uniform(lo, hi) * scale)
