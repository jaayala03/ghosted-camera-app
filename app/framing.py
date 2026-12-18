"""Auto framing: a "virtual camera" that crops and follows the person.

Works in sensor coordinates (the full webcam image). The output is
the cropped window, scaled to the output size. Movement with a dead zone
and exponential smoothing so it feels like a camera operator, not a
jittery crop.
"""
from __future__ import annotations

import math

import cv2
import numpy as np


class AutoFramer:
    def __init__(self, sensor_w: int, sensor_h: int, out_w: int, out_h: int) -> None:
        self.sw, self.sh = sensor_w, sensor_h
        self.ow, self.oh = out_w, out_h
        self.aspect = out_w / out_h
        self.hmax = min(sensor_h, sensor_w / self.aspect)  # largest possible crop
        self.cx, self.cy, self.h = sensor_w / 2, sensor_h / 2, self.hmax
        self.target = (self.cx, self.cy, self.h)
        self.lost = 0.0

    # ------------------------------------------------------------------ target
    def _person_target(self, mask: np.ndarray, zoom_max: float) -> tuple[float, float, float] | None:
        mh, mw = mask.shape
        sel = mask > 0.5
        if sel.mean() < 0.01:
            return None
        rows = np.where(sel.any(axis=1))[0]
        top, bottom = rows[0], rows[-1]
        # Horizontal position: center of mass of head and shoulders (arms don't drag it).
        upper = sel[top : top + max(2, int((bottom - top) * 0.4))]
        xs = np.nonzero(upper)[1]
        cx_m = float(np.median(xs)) if len(xs) else mw / 2
        sx, sy = self.sw / mw, self.sh / mh
        top_s, bot_s, cx_s = top * sy, (bottom + 1) * sy, cx_m * sx
        person_h = bot_s - top_s
        h = float(np.clip(person_h * 1.3, self.hmax / zoom_max, self.hmax))
        cy = top_s - 0.12 * h + h / 2  # the head sits ~12 % from the top edge
        return cx_s, cy, h

    def update(self, mask: np.ndarray, dt: float, enabled: bool, freeze: bool, zoom_max: float) -> None:
        if freeze:
            return
        full = (self.sw / 2, self.sh / 2, self.hmax)
        raw = self._person_target(mask, max(1.0, zoom_max)) if enabled else full
        if raw is None:
            self.lost += dt
            raw = self.target if self.lost < 2.0 else full
        else:
            self.lost = 0.0
        # Dead zone: only change target if the change is noticeable.
        tx, ty, th = self.target
        if abs(raw[0] - tx) > 0.07 * th or abs(raw[1] - ty) > 0.07 * th or abs(raw[2] - th) > 0.10 * th or not enabled:
            self.target = raw
        tx, ty, th = self.target
        a_pos = 1 - math.exp(-dt / 0.45)
        a_zoom = 1 - math.exp(-dt / 0.9)
        self.cx += (tx - self.cx) * a_pos
        self.cy += (ty - self.cy) * a_pos
        self.h += (th - self.h) * a_zoom
        self._clamp()

    def _clamp(self) -> None:
        self.h = min(self.h, self.hmax)
        w = self.h * self.aspect
        self.cx = min(max(self.cx, w / 2), self.sw - w / 2)
        self.cy = min(max(self.cy, self.h / 2), self.sh - self.h / 2)

    # ------------------------------------------------------------------ transform
    @property
    def zoom(self) -> float:
        return self.hmax / self.h

    def matrix(self, scale: float = 1.0) -> np.ndarray:
        """Sensor→output affine. scale allows applying it to downscaled sensor images."""
        w = self.h * self.aspect
        x0, y0 = self.cx - w / 2, self.cy - self.h / 2
        s = self.ow / w
        return np.array([[s / scale, 0, -x0 * s], [0, s / scale, -y0 * s]], np.float32)

    def view(self, img: np.ndarray, interp: int = cv2.INTER_LINEAR) -> np.ndarray:
        """Applies the framing to an image in sensor coordinates (or proportionally downscaled)."""
        scale = img.shape[1] / self.sw
        return cv2.warpAffine(img, self.matrix(scale), (self.ow, self.oh), flags=interp, borderMode=cv2.BORDER_REPLICATE)
