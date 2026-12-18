"""Common base for exit/return effects.

Interface used by the engine:
  start(mode, mask, duration)   mode = "out" (vanish) | "in" (come back)
  render(frame, mask, bg, dt)   → (frame, done)
  busy, mode, progress

Each effect implements draw() on a region of interest (ROI) around the
person: processing only that area keeps it real time.
"""
from __future__ import annotations

import cv2
import numpy as np


def smooth(e0: float, e1: float, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def glow(img: np.ndarray, sigma: float = 3.0, gain: float = 1.0) -> np.ndarray:
    """Cheap diffuse glow (at 1/4 resolution)."""
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(1, w // 4), max(1, h // 4)), interpolation=cv2.INTER_AREA)
    g = cv2.resize(cv2.GaussianBlur(small, (0, 0), sigma), (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.convertScaleAbs(g, alpha=gain) if gain != 1.0 else g


def person_box(mask: np.ndarray, thr: float = 0.4) -> tuple[int, int, int, int, float] | None:
    """(top, bottom, left, right, cx) of the person; cx = center of head and shoulders."""
    sel = mask > thr
    rows = np.where(sel.any(axis=1))[0]
    cols = np.where(sel.any(axis=0))[0]
    if not len(rows):
        return None
    top, bottom = int(rows[0]), int(rows[-1])
    upper = sel[top : top + max(2, int((bottom - top) * 0.4))]
    xs = np.nonzero(upper)[1]
    cx = float(np.median(xs)) if len(xs) else float(cols.mean())
    return top, bottom, int(cols[0]), int(cols[-1]), cx


def blend(bg: np.ndarray, fg: np.ndarray, a: np.ndarray) -> np.ndarray:
    a = a.astype(np.float32)
    return cv2.blendLinear(bg, fg, cv2.subtract(1.0, a), a)


class Effect:
    key = "base"
    name = "Base"
    # ROI margins as a fraction of the person's width / height.
    pad_x = 0.25
    pad_top = 0.15
    # Transformation effects: object that takes your place while you are away.
    prop_key: str | None = None

    def prop_state(self, p: float) -> tuple[float, float]:
        """(opacity, scale) of the object for the effect's progress."""
        return 1.0, 1.0

    def __init__(self) -> None:
        self.mode: str | None = None
        self.t = 0.0
        self.duration = 3.0
        self.roi: tuple[int, int, int, int] | None = None
        self.rng = np.random.default_rng()
        self.last_mode: str | None = None

    @property
    def away(self) -> bool:
        """Finished vanishing and you are still away."""
        return self.mode is None and self.last_mode == "out"

    # ------------------------------------------------------------------ state
    @property
    def progress(self) -> float:
        return min(1.0, self.t / self.duration) if self.duration > 0 else 1.0

    @property
    def busy(self) -> bool:
        return self.mode is not None or self.residue()

    def residue(self) -> bool:
        """True while visible leftovers (particles, smoke...) remain after finishing."""
        return False

    # ------------------------------------------------------------------ ROI
    def roi_for(self, mask: np.ndarray) -> tuple[int, int, int, int]:
        H, W = mask.shape
        b = person_box(mask, 0.3)
        if b is None:
            return 0, H, 0, W
        top, bottom, left, right, _ = b
        pw, ph = right - left, bottom - top
        x0 = int(max(0, left - self.pad_x * pw))
        x1 = int(min(W, right + self.pad_x * pw))
        y0 = int(max(0, top - self.pad_top * ph))
        return y0, H, x0, x1

    def start(self, mode: str, mask: np.ndarray, duration: float) -> None:
        self.roi = self.roi_for(mask)
        y0, y1, x0, x1 = self.roi
        self.mode = mode
        self.last_mode = mode  # after finishing: "out" = you are away (notices can be drawn)
        self.t = 0.0
        self.duration = max(0.5, duration)
        self.on_start(np.ascontiguousarray(mask[y0:y1, x0:x1]))

    def on_start(self, mask: np.ndarray) -> None:  # noqa: B027
        pass

    # ------------------------------------------------------------------ render
    def render(self, frame: np.ndarray, mask: np.ndarray, bg: np.ndarray, dt: float) -> tuple[np.ndarray, bool]:
        H, W = mask.shape
        if self.roi is None or self.roi[1] > H or self.roi[3] > W:
            self.roi = (0, H, 0, W)
        self.t += dt
        y0, y1, x0, x1 = self.roi
        if (y0, y1, x0, x1) == (0, H, 0, W):
            out = self.draw(frame, mask, bg, dt, self.progress)
        else:
            crop = lambda a: np.ascontiguousarray(a[y0:y1, x0:x1])  # noqa: E731
            part = self.draw(crop(frame), crop(mask), crop(bg), dt, self.progress)
            out = bg.copy()
            out[y0:y1, x0:x1] = part
        if self.mode is not None and self.t >= self.duration:
            self.mode = None
        return out, self.mode is None and not self.residue()

    def draw(self, frame: np.ndarray, mask: np.ndarray, bg: np.ndarray, dt: float, p: float) -> np.ndarray:
        """Composite in the ROI. p = progress 0..1. With self.mode None: only background + leftovers."""
        raise NotImplementedError
