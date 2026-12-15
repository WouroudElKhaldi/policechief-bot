"""OCR + screen understanding. Uses RapidOCR (ONNX, CPU-only, no GPU needed)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .numbers import parse_amount


@dataclass
class TextBox:
    text: str
    box: tuple[int, int, int, int]   # x1, y1, x2, y2 in screen pixels
    conf: float


class OCR:
    def __init__(self):
        self._engine = None

    def _get(self):
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR
            self._engine = RapidOCR()
        return self._engine

    def read(self, img: np.ndarray, offset: tuple[int, int] = (0, 0)) -> list[TextBox]:
        result, _ = self._get()(img)
        boxes = []
        for pts, text, conf in result or []:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            boxes.append(TextBox(text=str(text),
                                 box=(int(min(xs)) + offset[0], int(min(ys)) + offset[1],
                                      int(max(xs)) + offset[0], int(max(ys)) + offset[1]),
                                 conf=float(conf)))
        return boxes


class Vision:
    def __init__(self, screens_cfg: dict, ocr: OCR | None = None):
        self.cfg = screens_cfg
        self.ocr = ocr or OCR()
        self.ref_w, self.ref_h = screens_cfg.get("resolution", [1080, 2400])

    def _scale_region(self, region, img) -> tuple[int, int, int, int]:
        h, w = img.shape[:2]
        sx, sy = w / self.ref_w, h / self.ref_h
        x1, y1, x2, y2 = region
        return int(x1 * sx), int(y1 * sy), int(x2 * sx), int(y2 * sy)

    @staticmethod
    def merge_line(boxes: list[TextBox]) -> str:
        """Join one line of OCR pieces left→right, removing characters duplicated where
        neighbouring boxes overlap ('80' + '0.2M' → '80.2M')."""
        out, prev_x2 = "", None
        for b in sorted(boxes, key=lambda b: b.box[0]):
            text = b.text.strip()
            x1, x2 = b.box[0], b.box[2]
            if prev_x2 is not None and x1 < prev_x2 and text:
                char_w = max(1.0, (x2 - x1) / len(text))
                drop = int(round((prev_x2 - x1) / char_w))
                text = text[drop:]
            out += text
            prev_x2 = x2 if prev_x2 is None else max(prev_x2, x2)
        return out

    def read_number(self, crop: np.ndarray) -> int | None:
        """Read twice at different scales; only trust the number if both reads agree."""
        import cv2
        crop = cv2.copyMakeBorder(crop, 12, 12, 12, 12, cv2.BORDER_REPLICATE)
        reads = []
        for scale in (2.0, 3.0):
            big = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            reads.append(parse_amount(self.merge_line(self.ocr.read(big))))
        a, b = reads
        if a is None or b is None:
            return None            # unsure → unreadable → guards refuse to spend that resource
        return a if abs(a - b) <= max(a, b) * 0.01 else None

    def read_resources(self, img: np.ndarray) -> dict[str, int | None]:
        out: dict[str, int | None] = {}
        for name, region in self.cfg.get("resource_regions", {}).items():
            x1, y1, x2, y2 = self._scale_region(region, img)
            crop = img[y1:y2, x1:x2]
            out[name] = self.read_number(crop) if crop.size else None
        return out

    def read_screen(self, img: np.ndarray) -> list[TextBox]:
        return self.ocr.read(img)

    def identify(self, boxes: list[TextBox]) -> str:
        joined = " ".join(b.text.lower() for b in boxes)
        best, best_hits = "unknown", 0
        for screen, words in self.cfg.get("screen_signatures", {}).items():
            hits = sum(1 for w in words if w.lower() in joined)
            if hits > best_hits:
                best, best_hits = screen, hits
        return best
