"""Teach the bot where buttons are on YOUR phone.

    python -m tools.calibrate click        click buttons / drag regions on a live screenshot
    python -m tools.calibrate ocr          print every text the OCR sees (for screen signatures)
    python -m tools.calibrate shot         save a screenshot to data/screens/
    python -m tools.calibrate tap NAME     tap one calibrated button to test it
    python -m tools.calibrate missing      list buttons you haven't calibrated yet

In `click` mode:
    left-click            → name a BUTTON at that point (e.g. open_mail, resource_tab.gas)
    left-drag             → name a REGION (e.g. resource_regions.gas, chat_region)
    r                     → refresh the screenshot (navigate on the phone first)
    q / Esc               → quit
Everything is saved to data/calibration.yaml, which overrides config/screens.yaml.
"""
from __future__ import annotations

import sys
import time

import yaml

from bot import CONFIG_DIR, DATA_DIR
from bot.adb import ADBDevice

CAL = DATA_DIR / "calibration.yaml"


def load_cal() -> dict:
    return yaml.safe_load(CAL.read_text(encoding="utf-8")) if CAL.exists() else {}


def save_cal(cal: dict) -> None:
    CAL.parent.mkdir(parents=True, exist_ok=True)
    CAL.write_text(yaml.safe_dump(cal, sort_keys=True, allow_unicode=True), encoding="utf-8")


def _set(d: dict, dotted: str, value) -> None:
    parts = dotted.split(".")
    for p in parts[:-1]:
        d = d.setdefault(p, {})
    d[parts[-1]] = value


def all_button_names(screens: dict) -> list[str]:
    names = list(screens.get("buttons", {}))
    for group in ("resource_tab", "troop_tab", "squad_slot"):
        names += [f"{group}.{k}" for k in screens.get(group, {})]
    return names


def calibrated_names(cal: dict) -> set[str]:
    out = set(cal.get("buttons", {}))
    for group in ("resource_tab", "troop_tab", "squad_slot"):
        out |= {f"{group}.{k}" for k in cal.get(group, {})}
    return out


def cmd_click(dev: ADBDevice) -> None:
    import cv2
    screens = yaml.safe_load((CONFIG_DIR / "screens.yaml").read_text(encoding="utf-8"))
    cal = load_cal()
    w, h = dev.screen_size()
    cal["resolution"] = [w, h]
    save_cal(cal)
    scale = 900 / h
    state = {"img": None, "start": None, "dirty": True}

    def grab():
        state["img"] = cv2.resize(dev.screenshot(), (int(w * scale), int(h * scale)))

    def ask(prompt, choices):
        todo = [c for c in choices if c not in calibrated_names(load_cal())]
        print(f"\n{prompt}\n  not yet calibrated: {', '.join(todo[:30]) or '—'}")
        return input("  name (Enter to skip): ").strip()

    def on_mouse(event, x, y, flags, _):
        if event == cv2.EVENT_LBUTTONDOWN:
            state["start"] = (x, y)
        elif event == cv2.EVENT_LBUTTONUP and state["start"]:
            (x0, y0), state["start"] = state["start"], None
            X0, Y0, X1, Y1 = (int(v / scale) for v in (x0, y0, x, y))
            cal_now = load_cal()
            if abs(X1 - X0) < 15 and abs(Y1 - Y0) < 15:
                name = ask(f"Button at ({X1}, {Y1})", all_button_names(screens))
                if name:
                    cost = input("  cost? [none]/resources/gems/DANGER: ").strip() or "none"
                    target = name if "." in name else f"buttons.{name}"
                    _set(cal_now, target, {"xy": [X1, Y1], "cost": cost})
                    save_cal(cal_now)
                    print(f"  saved {target} = ({X1}, {Y1}) cost={cost}")
            else:
                region = [min(X0, X1), min(Y0, Y1), max(X0, X1), max(Y0, Y1)]
                name = ask(f"Region {region}", [f"resource_regions.{r}" for r in
                                                 ("cash", "ammo", "electricity", "gas", "gems")] + ["chat_region"])
                if name:
                    _set(cal_now, name, region)
                    save_cal(cal_now)
                    print(f"  saved {name} = {region}")

    grab()
    cv2.namedWindow("calibrate", cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback("calibrate", on_mouse)
    print(__doc__)
    while True:
        cv2.imshow("calibrate", state["img"])
        k = cv2.waitKey(50) & 0xFF
        if k in (ord("q"), 27):
            break
        if k == ord("r"):
            grab()
    cv2.destroyAllWindows()


def cmd_ocr(dev: ADBDevice) -> None:
    from bot.vision import OCR
    for b in OCR().read(dev.screenshot()):
        print(f"{b.box}  {b.conf:.2f}  {b.text}")


def cmd_shot(dev: ADBDevice) -> None:
    import cv2
    out = DATA_DIR / "screens" / f"screen_{int(time.time())}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), dev.screenshot())
    print(f"saved {out}")


def cmd_tap(dev: ADBDevice, name: str) -> None:
    from bot.guards import MoneyGuard
    from bot.screens import load_screens
    screens = load_screens()
    node = screens if "." in name else screens["buttons"]
    for p in name.split("."):
        node = node[p]
    if node.get("cost") == "DANGER":
        print("refusing: that button is marked DANGER")
        return
    from bot.vision import OCR
    boxes = OCR().read(dev.screenshot())
    v = MoneyGuard.scan_texts([b.text for b in boxes])
    if v.dangerous:
        print(f"refusing: {v.reason}")
        return
    rw, rh = screens.get("resolution", [1080, 2400])
    w, h = dev.screen_size()
    x, y = int(node["xy"][0] * w / rw), int(node["xy"][1] * h / rh)
    dev.tap(x, y)
    print(f"tapped {name} at ({x}, {y})")


def cmd_missing() -> None:
    screens = yaml.safe_load((CONFIG_DIR / "screens.yaml").read_text(encoding="utf-8"))
    done = calibrated_names(load_cal())
    todo = [n for n in all_button_names(screens) if n not in done]
    print(f"{len(done)} calibrated, {len(todo)} left:\n  " + "\n  ".join(todo))


def main() -> None:
    args = sys.argv[1:] or ["click"]
    if args[0] == "missing":
        return cmd_missing()
    dev = ADBDevice()
    {"click": lambda: cmd_click(dev), "ocr": lambda: cmd_ocr(dev), "shot": lambda: cmd_shot(dev),
     "tap": lambda: cmd_tap(dev, args[1])}[args[0]]()


if __name__ == "__main__":
    main()
