"""Glitch: digital signal failure (cuts, shifts, RGB aberration) and you disappear."""
from __future__ import annotations

import cv2
import numpy as np

from .base import Effect, blend, smooth


class GlitchEffect(Effect):
    key = "glitch"
    name = "Glitch"
    pad_x = 0.35

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        h, w = mask.shape
        pe = p if self.mode == "out" else 1.0 - p
        rng = self.rng
        g = float(smooth(0.0, 0.25, pe))  # glitch intensity
        alpha = 1.0 - float(smooth(0.45, 0.92, pe))
        if rng.random() < 0.18 * g:  # flickers: the signal "drops" for a few frames
            alpha *= rng.uniform(0.0, 0.4)

        person = frame.copy()
        pm = mask.copy()
        # Shifted horizontal stripes.
        y = 0
        while y < h:
            bh = int(rng.integers(4, 42))
            if rng.random() < 0.45 * g:
                dx = int(rng.normal(0, 40 * g))
                person[y : y + bh] = np.roll(person[y : y + bh], dx, axis=1)
                pm[y : y + bh] = np.roll(pm[y : y + bh], dx, axis=1)
            y += bh
        # Chromatic aberration.
        k = int(2 + 10 * g)
        b, gch, r = cv2.split(person)
        person = cv2.merge([np.roll(b, -k, axis=1), gch, np.roll(r, k, axis=1)])
        # Blocks of "broken pixels".
        for _ in range(int(8 * g)):
            bw, bh = int(rng.integers(20, 120)), int(rng.integers(4, 18))
            bx, by = int(rng.integers(0, max(1, w - bw))), int(rng.integers(0, max(1, h - bh)))
            if pm[by : by + bh, bx : bx + bw].mean() > 0.2:
                person[by : by + bh, bx : bx + bw] = rng.integers(0, 255, 3)
        # Scanlines.
        person[::2] = cv2.convertScaleAbs(person[::2], alpha=1.0 - 0.25 * g)
        return blend(bg, person, pm * alpha)
