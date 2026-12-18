"""Ninja smoke: a burst of smoke covers you; when it clears you're gone."""
from __future__ import annotations

import cv2
import numpy as np

from .base import Effect, blend, person_box, smooth

S = 4  # the smoke is computed at 1/4 resolution


def _sprite(n: int = 64) -> np.ndarray:
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    d = np.sqrt((xx - n / 2 + 0.5) ** 2 + (yy - n / 2 + 0.5) ** 2) / (n / 2)
    return np.clip(np.exp(-(d**2) * 3.0) - 0.05, 0, 1).astype(np.float32)


def _fbm(h: int, w: int, rng) -> np.ndarray:
    """Smooth fractal noise (so the smoke has swirls)."""
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for scale in (16, 8, 4):
        small = rng.random((max(2, h // scale), max(2, w // scale))).astype(np.float32)
        acc += amp * cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    acc /= tot
    return np.clip((acc - acc.min()) / max(1e-6, np.ptp(acc)), 0, 1)


class SmokeEffect(Effect):
    key = "smoke"
    name = "Humo ninja"
    pad_x = 0.7
    pad_top = 0.45

    def on_start(self, mask: np.ndarray) -> None:
        h, w = mask.shape
        rng = self.rng
        self.sprite = _sprite()
        self.tex = _fbm(h // S * 2, w // S * 2, rng)  # twice the size so it can be shifted
        b = person_box(mask)
        ys, xs = np.nonzero(mask[::4, ::4] > 0.5)
        if b is None or not len(ys):
            cx, cy, ph = w / 2, h / 2, h * 0.6
            ys, xs = np.array([cy / 4]), np.array([cx / 4])
        else:
            top, bottom, left, right, cx = b
            ph = bottom - top
            cy = top + 0.45 * ph
        self.center = (cx, cy)
        n = 80
        idx = rng.integers(0, len(ys), n)
        px = xs[idx] * 4 + rng.normal(0, 12, n)
        py = ys[idx] * 4 + rng.normal(0, 12, n)
        ang = np.arctan2(py - cy, px - cx) + rng.normal(0, 0.4, n)
        spd = rng.uniform(40, 220, n)
        self.p = np.stack([px, py], 1).astype(np.float32)
        self.v = np.stack([np.cos(ang) * spd, np.sin(ang) * spd - 50], 1).astype(np.float32)
        self.r0 = rng.uniform(0.07, 0.16, n).astype(np.float32) * ph
        self.grow = rng.uniform(0.8, 1.8, n).astype(np.float32)
        self.delay = rng.uniform(0.0, 0.07, n).astype(np.float32)
        shade = rng.uniform(0.75, 1.05, n)[:, None]
        self.col = np.clip(np.array([205, 200, 195]) * shade, 0, 255).astype(np.float32)  # bluish gray
        # Debris / sparks.
        m = 36
        a2 = rng.uniform(0, 2 * np.pi, m)
        s2 = rng.uniform(350, 900, m)
        self.dp = np.tile(np.array([[cx, cy]], np.float32), (m, 1)) + rng.normal(0, 20, (m, 2)).astype(np.float32)
        self.dv = np.stack([np.cos(a2) * s2, np.sin(a2) * s2 - 200], 1).astype(np.float32)

    def _smoke(self, shape, p: float):
        h, w = shape
        sh, sw = -(-h // S), -(-w // S)
        dens = np.zeros((sh, sw), np.float32)
        colr = np.zeros((sh, sw, 3), np.float32)
        t = self.t
        fade = 1.0 - float(smooth(0.35, 1.0, p))
        for i in range(len(self.r0)):
            age = t - self.delay[i] * self.duration
            if age <= 0:
                continue
            k = float(smooth(0.0, 0.12, age))  # fast appearance
            r = self.r0[i] * (1.0 + self.grow[i] * min(age, 2.5)) / S
            drag = 1.0 - np.exp(-age * 2.2)  # the smoke slows down
            x = (self.p[i, 0] + self.v[i, 0] / 2.2 * drag) / S
            y = (self.p[i, 1] + self.v[i, 1] / 2.2 * drag - 25 * age) / S
            size = int(max(4, r * 2))
            x0, y0 = int(x - size / 2), int(y - size / 2)
            xa, ya, xb, yb = max(0, x0), max(0, y0), min(sw, x0 + size), min(sh, y0 + size)
            if xa >= xb or ya >= yb:
                continue
            spr = cv2.resize(self.sprite, (size, size), interpolation=cv2.INTER_LINEAR)
            spr = spr[ya - y0 : yb - y0, xa - x0 : xb - x0] * (k * fade * 0.85)
            d = dens[ya:yb, xa:xb]
            dens[ya:yb, xa:xb] = 1.0 - (1.0 - d) * (1.0 - spr)
            c = colr[ya:yb, xa:xb]
            colr[ya:yb, xa:xb] = c * (1 - spr[..., None]) + self.col[i] * spr[..., None]
        # Swirls: modulate with moving noise.
        oy = int(t * 18) % (self.tex.shape[0] - sh) if self.tex.shape[0] > sh else 0
        ox = int(t * 9) % (self.tex.shape[1] - sw) if self.tex.shape[1] > sw else 0
        tex = self.tex[oy : oy + sh, ox : ox + sw]
        if tex.shape == dens.shape:
            dens *= 0.55 + 0.75 * tex
            colr *= (0.8 + 0.35 * tex)[..., None]
        dens = np.clip(dens, 0, 1)
        dens = cv2.resize(dens, (w, h), interpolation=cv2.INTER_LINEAR)
        colr = cv2.resize(np.clip(colr, 0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
        return dens, colr

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        h, w = mask.shape
        if self.mode == "out":
            pa = 1.0 - float(smooth(0.12, 0.24, p))
        else:
            pa = float(smooth(0.16, 0.30, p))
        out = blend(bg, frame, mask * pa) if pa > 0 else bg.copy()
        # Initial flash.
        fl = float(1.0 - smooth(0.0, 0.10, p))
        if fl > 0.02:
            cx, cy = self.center
            yy, xx = np.ogrid[0:h, 0:w]
            rad = max(h, w) * 0.35
            f = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)) * 3).astype(np.float32) * fl * 0.8
            out = blend(out, np.full_like(out, 255), f)
        # Debris.
        age = self.t
        if age < 0.6:  # sparks shooting out (added, so they fade without smearing)
            pos = self.dp + self.dv * age + np.array([0, 600], np.float32) * age * age
            tail = self.dp + self.dv * max(0.0, age - 0.035) + np.array([0, 600], np.float32) * max(0.0, age - 0.035) ** 2
            a = 1.0 - age / 0.6
            sparks = np.zeros_like(out)
            for (x1, y1), (x0, y0) in zip(pos.astype(int), tail.astype(int)):
                cv2.line(sparks, (int(x0), int(y0)), (int(x1), int(y1)), (int(90 * a), int(190 * a), int(255 * a)), 2, cv2.LINE_AA)
            out = cv2.add(out, sparks)
        dens, colr = self._smoke((h, w), p)
        return blend(out, colr, dens)
