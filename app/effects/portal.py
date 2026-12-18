"""Portal: a purple electric ring opens, pulls you in a spiral and closes."""
from __future__ import annotations

import cv2
import numpy as np

from .base import Effect, blend, glow, person_box, smooth


def _purple_lut() -> np.ndarray:
    t = np.linspace(0, 1, 256)
    stops = [  # BGR
        (0.00, (25, 5, 12)),
        (0.35, (120, 20, 70)),
        (0.65, (235, 60, 170)),
        (0.85, (255, 150, 235)),
        (1.00, (255, 235, 255)),
    ]
    out = np.zeros((256, 3))
    for i in range(3):
        out[:, i] = np.interp(t, [s[0] for s in stops], [s[1][i] for s in stops])
    return out.astype(np.uint8).reshape(256, 1, 3)


class PortalEffect(Effect):
    key = "portal"
    name = "Portal"

    def roi_for(self, mask):
        H, W = mask.shape
        b = person_box(mask)
        if b is None:
            self._geom = (W / 2, H / 2, min(H, W) * 0.35)
            return 0, H, 0, W
        top, bottom, left, right, cx = b
        ph = bottom - top
        cy = top + 0.42 * ph
        R = float(np.clip(0.55 * ph, 0.18 * H, 0.48 * H))
        self._geom = (cx, cy, R)
        m = 1.3 * R
        x0, x1 = int(max(0, min(left, cx - m))), int(min(W, max(right, cx + m)))
        y0, y1 = int(max(0, min(top, cy - m))), int(min(H, max(bottom + 1, cy + m)))
        return y0, y1, x0, x1

    def on_start(self, mask: np.ndarray) -> None:
        y0, _, x0, _ = self.roi
        cx, cy, R = self._geom
        self.c = (cx - x0, cy - y0)
        self.R = R
        h, w = mask.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.dx, self.dy = xx - self.c[0], yy - self.c[1]
        self.r = np.sqrt(self.dx**2 + self.dy**2)
        self.th = np.arctan2(self.dy, self.dx)
        # Half-resolution version for the vortex.
        self.r2 = cv2.resize(self.r, (w // 2, h // 2))
        self.th2 = cv2.resize(self.th, (w // 2, h // 2), interpolation=cv2.INTER_NEAREST)
        self.lut = _purple_lut()
        n = 90
        self.sa = self.rng.uniform(0, 2 * np.pi, n).astype(np.float32)  # ring sparks
        self.sv = self.rng.uniform(1.5, 4.0, n).astype(np.float32)
        self.so = self.rng.normal(0, 0.06, n).astype(np.float32)

    def _vortex(self, rr: float, shape) -> np.ndarray:
        h, w = shape
        t = self.t
        rn = self.r2 / max(rr, 1.0)
        # Two frequencies on the SAME spiral (if they spin differently, "dots" appear).
        arm = self.th2 + 2.4 * np.log1p(rn * 3.0)
        spiral = 0.5 + 0.5 * np.cos(4.0 * arm - t * 7.0)
        detail = 0.5 + 0.5 * np.cos(11.0 * arm - t * 11.0 + 1.3)
        v = 0.62 * spiral**1.5 + 0.28 * detail
        v *= smooth(0.0, 0.55, rn)  # dark center, like a tunnel
        v += 0.45 * smooth(0.75, 1.0, rn)  # brighter inner edge
        v8 = np.clip(v * 230, 0, 255).astype(np.uint8)
        col = cv2.LUT(cv2.merge([v8, v8, v8]), self.lut)
        return cv2.resize(col, (w, h), interpolation=cv2.INTER_LINEAR)

    def _ring(self, shape, rr: float, k: float) -> np.ndarray:
        h, w = shape
        over = np.zeros((h, w, 3), np.uint8)
        if rr < 2:
            return over
        cx, cy = self.c
        ang = np.linspace(0, 2 * np.pi, 220, dtype=np.float32)
        for j, (col, thick) in enumerate((((255, 70, 190), 7), ((255, 120, 230), 4), ((255, 230, 255), 2))):
            jitter = 1.0 + 0.035 * np.sin(ang * (7 + j * 3) + self.t * (18 + j * 7)) + self.rng.normal(0, 0.012, ang.size)
            pts = np.stack([cx + np.cos(ang) * rr * jitter, cy + np.sin(ang) * rr * jitter], 1)
            c = tuple(int(v * k) for v in col)
            cv2.polylines(over, [pts.astype(np.int32)], True, c, thick, cv2.LINE_AA)
        # Sparks spinning around the ring.
        a = self.sa + self.t * self.sv
        rad = rr * (1.0 + self.so + 0.05 * np.sin(self.t * 9 + self.sa * 5))
        xs = (cx + np.cos(a) * rad).astype(np.int32)
        ys = (cy + np.sin(a) * rad).astype(np.int32)
        ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
        for x, y in zip(xs[ok], ys[ok]):
            cv2.circle(over, (int(x), int(y)), 2, (255, int(200 * k), 255), -1, cv2.LINE_AA)
        return over

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        h, w = mask.shape
        # Ring opening (with a small bounce) and closing at the end.
        opening = float(smooth(0.0, 0.18, p))
        opening = opening * (1.0 + 0.12 * np.sin(np.pi * opening)) * (1.0 - float(smooth(0.80, 0.96, p)))
        rr = self.R * opening
        # How much of the person has been pulled in (reversed when coming back).
        suck = float(smooth(0.20, 0.80, p if self.mode == "out" else 1.0 - p))

        out = bg
        if rr > 2:
            disc = np.clip((rr - self.r) / 6.0, 0, 1).astype(np.float32)
            out = blend(out, self._vortex(rr, (h, w)), disc)

        # Person pulled in: shrinks toward the center spinning in a spiral.
        s = max(0.02, 1.0 - suck)
        if suck < 0.995:
            if suck > 0.001:
                phi = suck * 4.0 * np.pi * np.clip(1.0 - self.r / (self.R * 1.6), 0, 1)
                rs = self.r / s
                ths = self.th - phi
                mx = (self.c[0] + rs * np.cos(ths)).astype(np.float32)
                my = (self.c[1] + rs * np.sin(ths)).astype(np.float32)
                pf = cv2.remap(frame, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
                pm = cv2.remap(mask, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
                tint = np.full_like(pf, (200, 40, 150))
                pf = cv2.addWeighted(pf, 1 - 0.45 * suck, tint, 0.45 * suck, 0)
            else:
                pf, pm = frame, mask
            out = blend(out, pf, pm * (1.0 - float(smooth(0.85, 1.0, suck))))

        # Glowing electric ring.
        k = min(1.0, opening * 1.5)
        ring = self._ring((h, w), rr, k)
        out = cv2.add(out, ring)
        out = cv2.add(out, glow(ring, 4.0, 1.6))
        # Flash when closing.
        fl = float(smooth(0.86, 0.93, p) * (1.0 - smooth(0.93, 1.0, p)))
        if fl > 0.01:
            f = np.exp(-(self.r / (self.R * 0.6)) ** 2).astype(np.float32) * fl
            out = blend(out, np.full_like(out, (255, 200, 255)), f)
        return out
