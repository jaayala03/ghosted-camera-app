"""Teleport: a cyan energy beam dematerializes you among sparkles."""
from __future__ import annotations

import cv2
import numpy as np

from .base import Effect, blend, glow, person_box, smooth

CYAN = np.array([255, 225, 70], np.float32)  # BGR


class BeamEffect(Effect):
    key = "beam"
    name = "Teletransporte"
    pad_x = 0.3

    def roi_for(self, mask):
        y0, y1, x0, x1 = super().roi_for(mask)
        return 0, y1, x0, x1  # the beam comes down from the very top

    def on_start(self, mask: np.ndarray) -> None:
        h, w = mask.shape
        rng = self.rng
        b = person_box(mask)
        if b is None:
            self.cx, self.pw = w / 2, w * 0.4
        else:
            top, bottom, left, right, cx = b
            self.cx, self.pw = cx, max(40, right - left)
        # Dematerialization noise: vertical streaks + fine grain.
        cols = cv2.resize(rng.random((1, max(2, w // 3))).astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
        fine = cv2.GaussianBlur(rng.random((h, w)).astype(np.float32), (0, 0), 0.8)
        fine = (fine - fine.min()) / max(1e-6, np.ptp(fine))
        self.noise = (0.55 * cols + 0.45 * fine).astype(np.float32)
        xs = np.arange(w, dtype=np.float32)
        self.xd = xs - self.cx
        self.ys = np.arange(h, dtype=np.float32)[:, None]

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        h, w = mask.shape
        pe = p if self.mode == "out" else 1.0 - p
        rng = self.rng

        # Person: turns cyan and dematerializes in streaks.
        tint = 0.55 * float(smooth(0.08, 0.5, pe))
        cyan_img = np.full_like(frame, CYAN.astype(np.uint8))
        person = cv2.addWeighted(frame, 1 - tint, cyan_img, tint, 0)
        d = float(smooth(0.35, 0.85, pe))
        vis = np.clip((self.noise - d) / 0.08, 0, 1) if d > 0 else np.ones_like(self.noise)
        edge = np.clip(1.0 - np.abs(self.noise - d) / 0.05, 0, 1) * (d > 0.001) * (d < 0.999)
        out = blend(bg, person, cv2.multiply(mask, vis))

        # Energy intensity in a single channel; colored cyan at the end (much cheaper).
        inten = np.zeros((h, w), np.float32)
        if d > 0:  # bright dematerialization edges
            inten = cv2.multiply(edge.astype(np.float32), mask)

        # Vertical beam with energy bands moving down.
        bk = float(smooth(0.0, 0.15, p) * (1.0 - smooth(0.72, 1.0, p)))
        if bk > 0:
            # Narrow column (like a ray), not a curtain.
            bw = float(np.clip(self.pw * 0.16, 28, 110)) * (1.0 - 0.8 * float(smooth(0.65, 1.0, p))) + 3
            prof = np.exp(-((self.xd / bw) ** 2)).astype(np.float32)[None, :]
            bands = 0.75 + 0.25 * np.sin(self.ys * 0.16 - self.t * 30.0).astype(np.float32)
            core = np.exp(-((self.xd / (bw * 0.22)) ** 2)).astype(np.float32)[None, :]
            inten = cv2.add(inten, (bk * 0.9) * (0.5 * prof * bands + 0.75 * core))

        ov = cv2.merge([cv2.convertScaleAbs(inten, alpha=float(c)) for c in CYAN])
        # White sparkles twinkling over the silhouette.
        amount = float(smooth(0.05, 0.3, pe) * (1.0 - smooth(0.85, 1.0, pe)))
        ys, xs = np.nonzero(mask[::3, ::3] > 0.5)
        if amount > 0 and len(ys):
            k = int(450 * amount)
            idx = rng.integers(0, len(ys), k)
            sy, sx = ys[idx] * 3, xs[idx] * 3
            br = rng.integers(130, 255, k).astype(np.uint8)[:, None]
            ov[sy, sx] = np.maximum(ov[sy, sx], br)
            ov[np.clip(sy + 1, 0, h - 1), sx] = np.maximum(ov[np.clip(sy + 1, 0, h - 1), sx], br // 2)
            ov[sy, np.clip(sx + 1, 0, w - 1)] = np.maximum(ov[sy, np.clip(sx + 1, 0, w - 1)], br // 2)
        out = cv2.add(out, ov)
        return cv2.add(out, glow(ov, 5.0, 1.3))
