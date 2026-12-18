"""Transformations: you turn into an object.

- Milk carton: you shrink with a flash and a "MISSING" carton with your face appears.
- Paper bag: a burst of smoke and, when it clears, a bag is left.
"""
from __future__ import annotations

import cv2
import numpy as np

from .base import Effect, blend, glow, person_box, smooth
from .smoke import SmokeEffect


def _pop(q: float) -> float:
    """Scale with bounce (0 → 1.15 → 1)."""
    return float(q * (1.0 + 0.22 * np.sin(np.pi * q)))


class MilkEffect(Effect):
    key = "milk"
    name = "Cartón de leche"
    prop_key = "milk"
    pad_x = 0.45
    pad_top = 0.1

    def on_start(self, mask: np.ndarray) -> None:
        h, w = mask.shape
        b = person_box(mask)
        if b is None:
            self.anchor = (w / 2, h - 1)
            self.ph = h * 0.6
        else:
            top, bottom, _, _, cx = b
            self.anchor = (cx, min(h - 1, bottom))
            self.ph = max(40, bottom - top)
        n = 14
        self.ang = np.linspace(0, 2 * np.pi, n, endpoint=False) + self.rng.uniform(0, 0.4, n)
        self.spd = self.rng.uniform(0.7, 1.2, n)

    def _pe(self, p: float) -> float:
        return p if self.mode == "out" else 1.0 - p

    def prop_state(self, p: float) -> tuple[float, float]:
        q = float(smooth(0.36, 0.62, self._pe(p)))
        return (1.0 if q > 0 else 0.0), _pop(q)

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        h, w = mask.shape
        pe = self._pe(p)
        out = bg
        # Person shrinking toward the floor, turning white.
        s = 1.0 - float(smooth(0.04, 0.42, pe))
        if s > 0.02:
            ax, ay = self.anchor
            M = np.array([[s, 0, ax * (1 - s)], [0, s, ay * (1 - s)]], np.float32)
            pf = cv2.warpAffine(frame, M, (w, h), flags=cv2.INTER_LINEAR)
            pm = cv2.warpAffine(mask, M, (w, h), flags=cv2.INTER_LINEAR)
            wk = 0.75 * float(smooth(0.1, 0.42, pe))
            if wk > 0:
                pf = cv2.addWeighted(pf, 1 - wk, np.full_like(pf, 255), wk, 0)
            out = blend(out, pf, pm)
        # "Pop": small cloud and sparkles when the object appears.
        k = float(smooth(0.34, 0.45, pe) * (1.0 - smooth(0.5, 0.85, pe)))
        if k > 0.01:
            ax, ay = self.anchor
            cy = ay - self.ph * 0.25
            age = float(np.clip((pe - 0.34) / 0.5, 0, 1))
            dens = np.zeros((h // 4 + 1, w // 4 + 1), np.float32)
            for a, sp in zip(self.ang, self.spd):
                r = self.ph * (0.12 + 0.35 * age * sp)
                x, y = ax + np.cos(a) * r, cy + np.sin(a) * r * 0.6
                cv2.circle(dens, (int(x / 4), int(y / 4)), int(self.ph * (0.05 + 0.06 * age) / 4) + 1, 1.0, -1)
            dens = cv2.GaussianBlur(dens, (0, 0), 3)
            dens = cv2.resize(dens, (w, h))[:h, :w] * k * 0.9
            out = blend(out, np.full_like(out, 235), dens)
            stars = np.zeros_like(out)
            for a, sp in zip(self.ang[::2], self.spd[::2]):
                r = self.ph * (0.2 + 0.5 * age * sp)
                x, y = int(ax + np.cos(a + 0.3) * r), int(cy + np.sin(a + 0.3) * r * 0.7)
                L = int(6 + 10 * k)
                c = (int(255 * k),) * 3
                cv2.line(stars, (x - L, y), (x + L, y), c, 2, cv2.LINE_AA)
                cv2.line(stars, (x, y - L), (x, y + L), c, 2, cv2.LINE_AA)
            out = cv2.add(out, stars)
            out = cv2.add(out, glow(stars, 3.0, 1.5))
        # White flash at the moment of the swap.
        fl = float(smooth(0.33, 0.38, pe) * (1.0 - smooth(0.38, 0.48, pe)))
        if fl > 0.01:
            ax, ay = self.anchor
            yy, xx = np.ogrid[0:h, 0:w]
            f = np.exp(-(((xx - ax) ** 2 + (yy - (ay - self.ph * 0.3)) ** 2) / (self.ph * 0.5) ** 2)).astype(np.float32) * fl
            out = blend(out, np.full_like(out, 255), f)
        return out


class BagEffect(SmokeEffect):
    key = "bag"
    name = "Bolsa de papel"
    prop_key = "bag"

    def prop_state(self, p: float) -> tuple[float, float]:
        # The bag appears hidden by the smoke and also vanishes behind the smoke when you return.
        if self.mode == "in":
            return 1.0 - float(smooth(0.14, 0.26, p)), 1.0
        return float(smooth(0.18, 0.28, p)), 1.0
