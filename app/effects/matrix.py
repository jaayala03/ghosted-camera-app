"""Matrix effect: scan → body turned into 0/1 code → rain that collapses."""
from __future__ import annotations

import cv2
import numpy as np

CELL = 12  # px per cell (each cell = one digit)


def _smooth(e0: float, e1: float, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _make_sprites() -> np.ndarray:
    """0/1 digits rendered with a real monospace font (Qt); otherwise OpenCV."""
    out = []
    try:
        from PySide6.QtCore import QRect, Qt
        from PySide6.QtGui import QColor, QFont, QImage, QPainter

        for ch in ("0", "1"):
            img = QImage(CELL, CELL, QImage.Format.Format_Grayscale8)
            img.fill(0)
            p = QPainter(img)
            f = QFont("Consolas")
            f.setPixelSize(CELL + 1)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255))
            p.drawText(QRect(0, 0, CELL, CELL), int(Qt.AlignmentFlag.AlignCenter), ch)
            p.end()
            ptr = img.constBits()
            arr = np.frombuffer(ptr, np.uint8, img.bytesPerLine() * CELL).reshape(CELL, img.bytesPerLine())[:, :CELL]
            out.append(arr.astype(np.float32) / 255.0)
        if max(a.max() for a in out) > 0:
            return np.stack(out)
    except Exception:  # noqa: BLE001
        pass
    out = []
    for ch in ("0", "1"):
        s = np.zeros((CELL, CELL), np.uint8)
        (tw, th), _ = cv2.getTextSize(ch, cv2.FONT_HERSHEY_SIMPLEX, 0.38, 1)
        cv2.putText(s, ch, ((CELL - tw) // 2, (CELL + th) // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.38, 255, 1, cv2.LINE_AA)
        out.append(s.astype(np.float32) / 255.0)
    return np.stack(out)


def _make_lut() -> np.ndarray:
    """Intensity → color: dark green → Matrix green → almost white at the heads."""
    t = np.linspace(0, 1, 256)
    g = np.clip(t * 1.5, 0, 1) * 255
    b = (np.clip((t - 0.85) / 0.15, 0, 1) * 0.80 + t * 0.20) * 255
    r = (np.clip((t - 0.88) / 0.12, 0, 1) * 0.75 + t * 0.10) * 255
    lut = np.stack([b, g, r], axis=1).clip(0, 255).astype(np.uint8)
    return lut.reshape(256, 1, 3)


class MatrixEffect:
    name = "Matrix: lluvia de código"

    def __init__(self) -> None:
        self.sprites = _make_sprites()
        self.lut = _make_lut()
        self.rng = np.random.default_rng()
        self.shape: tuple[int, int] | None = None
        self.mode: str | None = None
        self.t = 0.0
        self.duration = 3.0
        self.buf: np.ndarray | None = None  # rain trails (persist between frames)
        self._reset_particles()

    # ------------------------------------------------------------------ setup
    def _reset_particles(self) -> None:
        z = np.zeros(0, np.float32)
        self.px, self.py, self.vx, self.vy, self.life, self.decay = z, z.copy(), z.copy(), z.copy(), z.copy(), z.copy()
        self.pch = np.zeros(0, np.int8)

    def _setup_grid(self, h: int, w: int) -> None:
        self.shape = (h, w)
        self.rows = -(-h // CELL)
        self.cols = -(-w // CELL)
        self.chars = self.rng.integers(0, 2, (self.rows, self.cols), dtype=np.int8)
        self.heads = self.rng.uniform(-self.rows, self.rows, self.cols).astype(np.float32)
        self.speeds = self.rng.uniform(14, 34, self.cols).astype(np.float32)
        self.trail = self.rng.uniform(5, 14, self.cols).astype(np.float32)
        self.buf = np.zeros((h, w), np.float32)

    def _roi_for(self, mask: np.ndarray) -> tuple[int, int, int, int]:
        """Area to process: the person's columns (+margin) from the head to the floor."""
        H, W = mask.shape
        cols = np.where(mask.max(axis=0) > 0.3)[0]
        rows = np.where(mask.max(axis=1) > 0.3)[0]
        if not len(cols):
            return 0, H, 0, W
        m = 6 * CELL
        x0, x1 = max(0, cols.min() - m), min(W, cols.max() + m)
        y0 = max(0, rows.min() - 3 * CELL)
        return y0, H, x0, x1

    def start(self, mode: str, mask: np.ndarray, duration: float) -> None:
        self.roi = self._roi_for(mask)
        y0, y1, x0, x1 = self.roi
        mask = mask[y0:y1, x0:x1]
        h, w = mask.shape
        if self.shape != (h, w):
            self._setup_grid(h, w)
            self._reset_particles()
        self.mode = mode
        self.t = 0.0
        self.duration = max(0.8, duration)
        rows = np.arange(self.rows, dtype=np.float32)[:, None]
        ys = np.where(mask.max(axis=1) > 0.4)[0]
        top, bot = (ys.min() / CELL, ys.max() / CELL) if len(ys) else (0.0, self.rows - 1.0)
        yn = np.clip((rows - top) / max(1.0, bot - top), 0, 1)  # 0 = head, 1 = feet
        col = cv2.GaussianBlur(self.rng.random((1, self.cols)).astype(np.float32), (0, 0), 1.5)
        col = (col - col.min()) / max(1e-6, np.ptp(col))
        rnd = self.rng.random((self.rows, self.cols)).astype(np.float32)
        if mode == "out":
            self.scan_t = (0.03 + 0.30 * yn).astype(np.float32)  # when the scan passes
            rel = 0.40 + 0.52 * (0.6 * col + 0.4 * rnd)
            self.release_t = np.maximum(rel, self.scan_t + 0.10).astype(np.float32)
            self.gone = np.zeros((self.rows, self.cols), bool)
        else:
            self.land_t = (0.04 + 0.50 * (0.6 * col + 0.4 * rnd)).astype(np.float32)
            self.unscan_t = (0.62 + 0.32 * (1.0 - yn)).astype(np.float32)  # bottom to top

    @property
    def progress(self) -> float:
        return min(1.0, self.t / self.duration) if self.duration > 0 else 1.0

    @property
    def busy(self) -> bool:
        return self.mode is not None or len(self.life) > 0 or (self.buf is not None and self._buf_hot)

    _buf_hot = False

    # ------------------------------------------------------------------ helpers
    def _up(self, cells: np.ndarray) -> np.ndarray:
        h, w = self.shape
        return cv2.resize(cells.astype(np.float32), (self.cols * CELL, self.rows * CELL), interpolation=cv2.INTER_NEAREST)[:h, :w]

    def _glyph_layer(self) -> np.ndarray:
        h, w = self.shape
        g = self.sprites[self.chars].transpose(0, 2, 1, 3).reshape(self.rows * CELL, self.cols * CELL)
        return g[:h, :w]

    def _rain(self, dt: float) -> np.ndarray:
        self.heads += self.speeds * dt
        wrap = self.heads - self.trail > self.rows
        self.heads[wrap] = self.rng.uniform(-10, 0, int(wrap.sum()))
        d = self.heads[None, :] - np.arange(self.rows, dtype=np.float32)[:, None]
        tr = self.trail[None, :]
        return np.where((d >= 0) & (d < tr), 1.0 - d / tr, 0.0).astype(np.float32)

    def _spawn(self, cells: np.ndarray, inten: np.ndarray) -> None:
        r, c = np.nonzero(cells)
        n = len(r)
        if not n:
            return
        rng = self.rng
        self.px = np.concatenate([self.px, (c * CELL).astype(np.float32)])
        self.py = np.concatenate([self.py, (r * CELL).astype(np.float32)])
        self.vx = np.concatenate([self.vx, rng.uniform(-12, 12, n).astype(np.float32)])
        self.vy = np.concatenate([self.vy, rng.uniform(0, 120, n).astype(np.float32)])
        self.life = np.concatenate([self.life, np.clip(inten[r, c] + 0.35, 0.5, 1.0).astype(np.float32)])
        self.decay = np.concatenate([self.decay, rng.uniform(0.45, 0.8, n).astype(np.float32)])
        self.pch = np.concatenate([self.pch, self.chars[r, c]])

    def _step_particles(self, dt: float) -> None:
        if not len(self.life):
            return
        self.vy = np.minimum(self.vy + 900.0 * dt, 1100.0)
        self.px += self.vx * dt
        self.py += self.vy * dt
        self.life -= self.decay * dt
        flip = self.rng.random(len(self.pch)) < 0.15
        self.pch[flip] ^= 1
        keep = (self.life > 0) & (self.py < self.shape[0])
        for name in ("px", "py", "vx", "vy", "life", "decay", "pch"):
            setattr(self, name, getattr(self, name)[keep])

    def _blit(self, xs: np.ndarray, ys: np.ndarray, vals: np.ndarray, chars: np.ndarray) -> None:
        h, w = self.shape
        buf, spr = self.buf, self.sprites
        for x, y, v, ch in zip(xs.astype(np.int32), ys.astype(np.int32), vals, chars):
            if x < 0 or y < 0 or x > w - CELL or y > h - CELL:
                continue
            reg = buf[y : y + CELL, x : x + CELL]
            np.maximum(reg, spr[ch] * v, out=reg)

    # ------------------------------------------------------------------ render
    roi: tuple[int, int, int, int] | None = None

    def render(self, frame: np.ndarray, mask: np.ndarray, bg: np.ndarray, dt: float) -> tuple[np.ndarray, bool]:
        """Returns (final uint8 frame, done). Only processes the person's area."""
        H, W = mask.shape
        if self.roi is None or self.roi[1] > H or self.roi[3] > W:
            self.roi = (0, H, 0, W)
        y0, y1, x0, x1 = self.roi
        if (y0, y1, x0, x1) == (0, H, 0, W):
            return self._render(frame, mask, bg, dt)
        crop = lambda a: np.ascontiguousarray(a[y0:y1, x0:x1])  # noqa: E731
        part, done = self._render(crop(frame), crop(mask), crop(bg), dt)
        out = bg.copy()
        out[y0:y1, x0:x1] = part
        return out, done

    def _render(self, frame: np.ndarray, mask: np.ndarray, bg: np.ndarray, dt: float) -> tuple[np.ndarray, bool]:
        h, w = mask.shape
        if self.shape != (h, w):
            self._setup_grid(h, w)
        self.t += dt
        p = min(1.0, self.t / self.duration)
        self.chars[self.rng.random((self.rows, self.cols)) < 0.05] ^= 1
        rain = self._rain(dt)
        # Trails fade (independent of the frame rate).
        self.buf *= 0.80 ** (dt * 30)

        comp = bg
        inten = None
        if self.mode is not None:
            mcell = cv2.resize(mask, (self.cols, self.rows), interpolation=cv2.INTER_AREA)
            lum = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            lcell = cv2.resize(lum, (self.cols, self.rows), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            code_i = 0.30 + 0.70 * lcell  # the body in code keeps its light/shadow
            code_i = code_i * (0.8 + 0.4 * self.rng.random((self.rows, self.cols), np.float32)) + 0.55 * rain

            if self.mode == "out":
                code = p >= self.scan_t
                newly = (p >= self.release_t) & ~self.gone
                self._spawn(newly & (mcell > 0.2), code_i)
                self.gone |= newly
                person_c = ~code
                code_c = code & ~self.gone
                band = np.clip(1.0 - np.abs(p - self.scan_t) / 0.025, 0, 1)
                tint = 0.35 * float(_smooth(0.0, 0.06, p))
            else:
                landed = p >= self.land_t
                person_c = p >= self.unscan_t
                code_c = landed & ~person_c
                band = np.clip(1.0 - np.abs(p - self.unscan_t) / 0.025, 0, 1) * (p < 0.99)
                tint = 0.35 * (1.0 - float(_smooth(0.9, 1.0, p)))
                # Digits falling into place.
                pend = (~landed) & (mcell > 0.2)
                r, c = np.nonzero(pend)
                if len(r):
                    ys = r * CELL - (self.land_t[r, c] - p) * self.duration * 900.0
                    self._blit(c * CELL, ys, np.full(len(r), 1.0, np.float32), self.chars[r, c])

            shp = (self.rows, self.cols)
            up_person, up_code, up_ci, up_band = (
                self._up(np.broadcast_to(x, shp)) for x in (person_c, code_c, np.clip(code_i, 0, 1.3), band)
            )
            a_person = cv2.multiply(mask, up_person)
            a_code = cv2.multiply(mask, up_code)

            # Person still visible: slight green tint + line flicker as the scan approaches.
            person = frame
            if tint > 0:
                green = cv2.merge([cv2.convertScaleAbs(lum, alpha=a) for a in (0.30, 1.05, 0.40)])
                person = cv2.addWeighted(frame, 1 - tint, green, tint, 0)
                person[::3] = cv2.convertScaleAbs(person[::3], alpha=0.85)
            comp = cv2.blendLinear(bg, person, 1.0 - a_person, a_person)
            # Area in code: darkened background so the digits stand out.
            dark = cv2.convertScaleAbs(comp, alpha=0.18)
            a_dark = a_code * 0.92
            comp = cv2.blendLinear(comp, dark, 1.0 - a_dark, a_dark)

            glyph = self._glyph_layer()
            inten = cv2.multiply(glyph, cv2.multiply(up_ci, a_code))
            band_px = cv2.multiply(up_band, mask)
            inten = cv2.add(inten, cv2.multiply(band_px, 0.55 + 0.45 * glyph))

            if self.t >= self.duration:
                self.mode = None

        self._step_particles(dt)
        if len(self.life):
            self._blit(self.px, self.py, self.life * 0.78, self.pch)

        total = self.buf if inten is None else cv2.max(self.buf, inten)
        self._buf_hot = bool(self.buf.max() > 0.03) if self.mode is None else True
        done = self.mode is None and not len(self.life) and not self._buf_hot
        if inten is None and not self._buf_hot and not len(self.life):
            return comp, done

        if self._buf_hot:
            # Shadow under the trails so the green stands out on light walls too.
            a_rain = np.minimum(self.buf * 0.55, 0.55)
            comp = cv2.blendLinear(comp, cv2.convertScaleAbs(comp, alpha=0.35), 1.0 - a_rain, a_rain)
        i8 = cv2.convertScaleAbs(total, alpha=255.0)
        color = cv2.LUT(cv2.merge([i8, i8, i8]), self.lut)
        small = cv2.resize(color, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 2.5), (w, h), interpolation=cv2.INTER_LINEAR)
        out = cv2.add(comp, color)
        out = cv2.addWeighted(out, 1.0, glow, 0.9, 0)
        return out, done
