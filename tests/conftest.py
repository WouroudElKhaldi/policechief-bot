import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.config import load_settings          # noqa: E402
from bot.screens import load_screens          # noqa: E402
from bot.vision import TextBox                # noqa: E402


class FakeDevice:
    """Pretends to be the phone. Records taps; scripts the foreground app."""

    def __init__(self, size=(1080, 2400)):
        self.size = size
        self.taps: list[tuple[int, int]] = []
        self.backs = 0
        self.foreground = "com.slg.policewar"
        self.on_tap = None            # optional hook(device, n_taps)

    def screen_size(self):
        return self.size

    def screenshot(self):
        import numpy as np
        return np.zeros((self.size[1], self.size[0], 3), np.uint8)

    def tap(self, x, y):
        self.taps.append((x, y))
        if self.on_tap:
            self.on_tap(self, len(self.taps))
        return x, y

    def swipe(self, x1, y1, x2, y2, ms=600):
        self.swipes = getattr(self, "swipes", 0) + 1

    def back(self):
        self.backs += 1
        if self.foreground != "com.slg.policewar":
            self.foreground = "com.slg.policewar"

    def foreground_package(self):
        return self.foreground

    def wake(self): ...
    def launch(self, pkg): ...
    def type_text(self, text): self.typed = text


class FakeOCR:
    def __init__(self, vision):
        self.vision = vision

    def read(self, img, offset=(0, 0)):
        return self.vision.texts


class FakeVision:
    def __init__(self, resources=None):
        self.resources = dict(resources or {"cash": 80_000_000, "ammo": 50_000_000,
                                             "electricity": 10_000_000, "gas": 3_000_000, "gems": 5000})
        self.texts: list[TextBox] = []
        self.ocr = FakeOCR(self)

    def read_resources(self, img):
        return dict(self.resources)

    def read_screen(self, img):
        return list(self.texts)

    def identify(self, boxes):
        return "hq"

    def _scale_region(self, region, img):
        return tuple(region)


@pytest.fixture
def settings(tmp_path):
    s = copy.deepcopy(load_settings(overrides_path=tmp_path / "none.json"))
    s["deepseek"]["api_key_env"] = "NO_SUCH_KEY_FOR_TESTS"
    return s


@pytest.fixture
def screens():
    s = load_screens()
    # pretend everything is calibrated at the placeholder coordinates
    names = list(s["buttons"])
    for g in ("resource_tab", "troop_tab", "squad_slot"):
        names += [f"{g}.{k}" for k in s[g]]
    s["_calibrated"] = names
    return s


@pytest.fixture
def make_engine(settings, screens, tmp_path):
    from bot.engine import Engine

    def _make(live=False, device=None, vision=None):
        settings["behaviour"]["dry_run"] = not live
        dev = device or (FakeDevice() if live else None)
        vis = vision or FakeVision()
        eng = Engine(settings=settings, screens=screens, device=dev, vision=vis, data_dir=tmp_path)
        return eng, dev, vis
    return _make
