"""Golden dust: you crumble into shiny dust carried away by the wind."""
from __future__ import annotations

import cv2
import numpy as np

from .base import Effect, blend, glow, smooth

CELL = 5
GOLD = np.array([60, 175, 235], np.float32)  # BGR
EMBER = np.array([40, 140, 255], np.float32)


class DustEffect(Effect):
    key = "dust"
    name = "Polvo dorado"
    pad_x = 0.3
    pad_top = 0.5

    def roi_for(self, mask):
        y0, y1, x0, x1 = super().roi_for(mask)
        # The wind blows to the right: leave room up to the edge.
        return y0, y1, x0, mask.shape[1]

    def __init__(self) -> None:
        super().__init__()
        self._clear()

    def _clear(self) -> None:
        z = np.zeros(0, np.float32)
        self.px, self.py, self.vx, self.vy, self.life, self.decay, self.ph = (z.copy() for _ in range(7))
        self.col = np.zeros((0, 3), np.float32)

    def residue(self) -> bool:
        return len(self.life) > 0

    def on_start(self, mask: np.ndarray) -> None:
        h, w = mask.shape
        self.rows, self.cols = -(-h // CELL), -(-w // CELL)
        r = np.arange(self.rows, dtype=np.float32)[:, None] / max(1, self.rows - 1)
        c = np.arange(self.cols, dtype=np.float32)[None, :] / max(1, self.cols - 1)
        noise = cv2.GaussianBlur(self.rng.random((self.rows, self.cols)).astype(np.float32), (0, 0), 2.5)
        noise = (noise - noise.min()) / max(1e-6, np.ptp(noise))
        # Crumbles from the top left, with ragged edges.
        diag = 0.55 * r + 0.45 * (1 - c) if self.mode == "out" else 0.55 * (1 - r) + 0.45 * c
        self.th = (0.06 + 0.72 * (0.55 * diag + 0.45 * noise)).astype(np.float32)
        self.gone = np.zeros((self.rows, self.cols), bool)
        if self.mode == "in":
            self._clear()

    def _up(self, cells: np.ndarray, shape) -> np.ndarray:
        h, w = shape
        return cv2.resize(cells.astype(np.float32), (self.cols * CELL, self.rows * CELL), interpolation=cv2.INTER_NEAREST)[:h, :w]

    def _spawn(self, cells, cellcol) -> None:
        r, c = np.nonzero(cells)
        r, c = np.repeat(r, 2), np.repeat(c, 2)
        n = len(r)
        if not n:
            return
        rng = self.rng
        col = cellcol[r, c] * 0.55 + GOLD * 0.45
        col *= rng.uniform(0.7, 1.35, (n, 1)).astype(np.float32)
        self.px = np.concatenate([self.px, (c * CELL + rng.uniform(0, CELL, n)).astype(np.float32)])
        self.py = np.concatenate([self.py, (r * CELL + rng.uniform(0, CELL, n)).astype(np.float32)])
        self.vx = np.concatenate([self.vx, rng.uniform(40, 200, n).astype(np.float32)])
        self.vy = np.concatenate([self.vy, rng.uniform(-110, -10, n).astype(np.float32)])
        self.life = np.concatenate([self.life, np.ones(n, np.float32)])
        self.decay = np.concatenate([self.decay, rng.uniform(0.45, 0.95, n).astype(np.float32)])
        self.ph = np.concatenate([self.ph, rng.uniform(0, 6.28, n).astype(np.float32)])
        self.col = np.concatenate([self.col, np.clip(col, 0, 255)])

    def _step(self, dt: float, shape) -> None:
        if not len(self.life):
            return
        self.vx += 140.0 * dt  # the wind speeds up
        self.vy += np.sin(self.ph + self.t * 5.0).astype(np.float32) * 90.0 * dt  # turbulence
        self.px += self.vx * dt
        self.py += self.vy * dt
        self.life -= self.decay * dt
        h, w = shape
        keep = (self.life > 0) & (self.px < w + 4) & (self.py > -4)
        if not keep.all():
            for n in ("px", "py", "vx", "vy", "life", "decay", "ph", "col"):
                setattr(self, n, getattr(self, n)[keep])

    @staticmethod
    def _splat(out, over, xs, ys, cols, a) -> None:
        """Draws 2×2 particles with transparency (vectorized)."""
        h, w = out.shape[:2]
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            x, y = xs + dx, ys + dy
            ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
            x, y, c, aa = x[ok], y[ok], cols[ok], a[ok][:, None]
            cur = out[y, x].astype(np.float32)
            out[y, x] = (cur * (1 - aa) + c * aa).astype(np.uint8)
            over[y, x] = np.minimum(255, c * aa * 0.6).astype(np.uint8)

    def draw(self, frame, mask, bg, dt, p):
        h, w = mask.shape
        out = bg
        if self.mode is not None:
            mcell = cv2.resize(mask, (self.cols, self.rows), interpolation=cv2.INTER_AREA)
            cellcol = cv2.resize(frame, (self.cols, self.rows), interpolation=cv2.INTER_AREA).astype(np.float32)
            if self.mode == "out":
                newly = (p >= self.th) & ~self.gone
                self._spawn(newly & (mcell > 0.3), cellcol)
                self.gone |= newly
                burn = np.clip(1.0 - (self.th - p) / 0.07, 0, 1) * ~self.gone
                alive = ~self.gone
            else:
                pe = 1.0 - p
                alive = pe < self.th
                burn = np.clip(1.0 - (pe - self.th + 0.07) / 0.07, 0, 1) * alive * (pe > self.th - 0.07)
            a = cv2.multiply(mask, self._up(alive, (h, w)))
            # Person slightly golden with a glowing edge where it crumbles.
            tint = 0.25 * float(smooth(0.0, 0.15, p if self.mode == "out" else 1 - p))
            person = cv2.addWeighted(frame, 1 - tint, np.full_like(frame, GOLD.astype(np.uint8)), tint, 0)
            bpx = self._up(burn, (h, w))
            if burn.any():
                ember = cv2.merge([cv2.convertScaleAbs(bpx, alpha=float(v)) for v in EMBER])
                person = cv2.add(person, ember)
            out = blend(bg, person, a)
            if self.mode == "in":
                self._incoming(out, mcell, cellcol, 1.0 - p)

        self._step(dt, (h, w))
        if len(self.life):
            out = out.copy() if out is bg else out
            over = np.zeros_like(out)
            a = np.clip(self.life * 1.3, 0, 1).astype(np.float32)
            self._splat(out, over, self.px.astype(np.int32), self.py.astype(np.int32), self.col, a)
            out = cv2.add(out, glow(over, 2.0, 2.0))
        if self.mode is not None and burn.any():
            out = cv2.add(out, glow(cv2.merge([cv2.convertScaleAbs(cv2.multiply(bpx, mask), alpha=float(v)) for v in EMBER]), 3.0))
        return out

    def _incoming(self, out, mcell, cellcol, pe) -> None:
        """Coming back: the dust flies in and settles into place."""
        win = 0.30
        dtime = (pe - self.th) * self.duration  # seconds until the cell appears
        pend = (dtime > 0) & (dtime < win * self.duration) & (mcell > 0.3)
        r, c = np.nonzero(pend)
        if not len(r):
            return
        tt = dtime[r, c]
        xs = (c * CELL + 2 + tt * 260).astype(np.int32)
        ys = (r * CELL + 2 - tt * 70 + np.sin(r * 0.7 + tt * 6) * 10).astype(np.int32)
        col = np.clip(cellcol[r, c] * 0.55 + GOLD * 0.45, 0, 255)
        a = np.clip(1.0 - tt / (win * self.duration), 0, 1).astype(np.float32)
        self._splat(out, np.zeros_like(out), xs, ys, col, a)
