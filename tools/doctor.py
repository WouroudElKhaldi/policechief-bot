"""Health check: python main.py --check"""
from __future__ import annotations

import os
import shutil


def _ok(msg):
    print(f"  ✅ {msg}")


def _bad(msg, fix):
    print(f"  ❌ {msg}\n     → {fix}")


def run() -> int:
    from bot.config import load_settings
    s = load_settings()
    problems = 0
    print("\nPolice Chief bot — doctor\n")

    if shutil.which("adb"):
        _ok("adb installed")
        from bot.adb import ADBDevice
        dev = ADBDevice(s["game"].get("device_serial"))
        if dev.connected():
            _ok(f"phone connected, screen {dev.screen_size()}")
            pkgs = dev.shell("pm list packages com.slg.policewar")
            if "com.slg.policewar" in pkgs:
                _ok("Police Chief installed")
            else:
                problems += 1
                _bad("Police Chief not found on the phone", "install it from Google Play")
        else:
            problems += 1
            _bad("no phone (or more than one) connected",
                 "enable USB debugging, plug in, accept the prompt, run `adb devices`")
    else:
        problems += 1
        _bad("adb not found", "install Android platform-tools and add to PATH")

    try:
        import numpy as np
        from bot.vision import OCR
        img = np.full((80, 400, 3), 255, np.uint8)
        import cv2
        cv2.putText(img, "80.2M", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (0, 0, 0), 3)
        text = " ".join(b.text for b in OCR().read(img))
        _ok(f"OCR works (read '{text}')") if text else _bad("OCR returned nothing", "reinstall rapidocr_onnxruntime")
    except Exception as e:
        problems += 1
        _bad(f"OCR failed: {e}", "pip install -r requirements.txt")

    key_env = s["deepseek"]["api_key_env"]
    if os.environ.get(key_env):
        try:
            from openai import OpenAI
            c = OpenAI(api_key=os.environ[key_env], base_url=s["deepseek"]["base_url"], timeout=30)
            c.chat.completions.create(model=s["deepseek"]["model"], max_tokens=5,
                                      messages=[{"role": "user", "content": "ping"}])
            _ok("DeepSeek key works")
        except Exception as e:
            problems += 1
            _bad(f"DeepSeek call failed: {e}", "check the key and your balance on platform.deepseek.com")
    else:
        _bad(f"{key_env} not set (bot still runs; free-text requests use the offline parser)",
             f"set {key_env}=sk-... before starting")

    if not os.environ.get(s["dashboard"]["password_env"]):
        _bad("dashboard password not set (dashboard will only open on this PC)",
             f"set {s['dashboard']['password_env']}=something-long to use it from your phone")

    print("\n  Reminder: Play Store → Settings → Authentication → Require authentication for purchases"
          " → 'For all purchases'. That's the last lock no bug can get past.\n")
    print("  All good!\n" if problems == 0 else f"  {problems} problem(s) to fix.\n")
    return 1 if problems else 0
