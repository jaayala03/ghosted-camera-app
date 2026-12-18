"""Video call pranks.

- Internet dropped: you freeze in stutters, the image pixelates, a loading spinner shows and
  when the image comes back you're gone ("Reconnecting…").
- VHS rewind: tape interference and you leave the shot backwards, in jerks.
"""
from __future__ import annotations

import cv2
import numpy as np

from ..i18n import register, tr
from .base import Effect, blend, smooth
from .overlay import box, composite, paste, pixelate, spinner, text, text_mask

register({
    "Your connection is unstable": "Tu conexión es inestable",
    "Reconnecting…": "Reconectando…",
})


def _full(mask):
    H, W = mask.shape
    return 0, H, 0, W


def _pill(out, msg: str, opacity: float):
    if opacity <= 0.01:
        return
    H, W = out.shape[:2]
    px = int(np.clip(H * 0.036, 14, 30))
    a = text_mask(msg, px, "Segoe UI", False, 1, False)
    x0, y1 = 22, H - 22
    x1, y0 = x0 + a.shape[1] + 2 * px + 16, y1 - int(px * 2.3)
    box(out, x0, y0, x1, y1, (32, 30, 28), 0.85 * opacity, radius=int(px * 1.15))
    cv2.circle(out, (x0 + px, (y0 + y1) // 2), max(3, px // 4), (60, 180, 250), -1, cv2.LINE_AA)
    text(out, msg, px, x0 + int(px * 1.8), (y0 + y1) // 2, (235, 235, 235), opacity, bold=False, align="left")


def _loading(out, t: float, opacity: float):
    if opacity <= 0.01:
        return
    H, W = out.shape[:2]
    r = int(H * 0.045)
    cx, cy = W // 2, H // 2
    m = np.zeros((4 * r, 4 * r), np.float32)
    cv2.circle(m, (2 * r, 2 * r), int(r * 1.7), 1.0, -1, cv2.LINE_AA)
    from .overlay import paste

    paste(out, cv2.GaussianBlur(m, (0, 0), r * 0.3), cx - 2 * r, cy - 2 * r, (0, 0, 0), 0.45 * opacity)
    spinner(out, cx, cy, r, t, (255, 255, 255), opacity, thick=max(3, r // 6))


class LagEffect(Effect):
    key = "lag"
    name = "Se me cayó el internet"
    BLOCKS = (1, 2, 3, 5, 8, 12)

    roi_for = staticmethod(_full)

    def on_start(self, mask):
        self.held = None
        self.hold_t = -1.0

    def _stutter(self, live, every: float):
        if self.held is None or self.t - self.hold_t >= every:
            self.held = live.copy()
            self.hold_t = self.t
        return self.held

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:  # away: "Reconnecting…" a little longer, then the image comes back clean
            if not self.away:
                return bg
            tg = self.t - self.duration
            op = 1.0 - float(smooth(3.0, 3.6, tg))
            if op <= 0.01:
                return bg
            out = bg.copy()
            _loading(out, self.t, op)
            _pill(out, tr("Reconnecting…"), op)
            return out
        live = composite(frame, mask, bg)
        if self.mode == "out":
            pe = p
            if pe < 0.14:  # jerks
                out = self._stutter(live, 0.22).copy()
            elif pe < 0.62:  # frozen and getting worse
                q = float(smooth(0.18, 0.55, pe))
                b = self.BLOCKS[min(5, int(q * 6))]
                out = pixelate(self._stutter(live, 99.0), b)
            else:  # the image comes back… without you
                q = 1.0 - float(smooth(0.66, 0.96, pe))
                out = pixelate(bg, self.BLOCKS[min(5, int(q * 5.99))])
            out = out.copy() if out is bg else out
            _loading(out, self.t, float(smooth(0.22, 0.3, pe)))
            if pe < 0.62:
                _pill(out, tr("Your connection is unstable"), float(smooth(0.28, 0.34, pe)))
            else:
                _pill(out, tr("Reconnecting…"), 1.0)
            return out
        # Coming back: frozen image that restarts in stutters and recovers quality.
        if p < 0.3:
            out = pixelate(bg, 8)
            out = out.copy() if out is bg else out
            _loading(out, self.t, 1.0)
            _pill(out, tr("Reconnecting…"), 1.0)
            return out
        if p < 0.62:
            q = float(smooth(0.3, 0.62, p))
            out = pixelate(self._stutter(live, 0.3), self.BLOCKS[max(1, 4 - int(q * 4))])
            out = out.copy()
            _loading(out, self.t, 1.0 - float(smooth(0.34, 0.42, p)))
            return out
        return pixelate(live, 2) if p < 0.75 else live


class VhsEffect(Effect):
    key = "vhs"
    name = "Rebobinado VHS"

    roi_for = staticmethod(_full)

    def on_start(self, mask):
        H, W = mask.shape
        from .base import person_box

        b = person_box(mask, 0.4)
        cx = b[4] if b else W / 2
        self.dir = -1 if cx < W / 2 else 1
        self.grain = self.rng.normal(0, 4.5, (H + 64, W + 64)).astype(np.float32)

    # ------------------------------------------------------------- tape look
    def _vhs(self, img, v: float):
        if v <= 0.01:
            return img
        H, W = img.shape[:2]
        t = self.t
        ycc = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
        y, cr, cb = cv2.split(ycc)
        sw = max(8, W // 6)
        cr = cv2.resize(cv2.resize(cr, (sw, H), interpolation=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_LINEAR)
        cb = cv2.resize(cv2.resize(cb, (sw, H), interpolation=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_LINEAR)
        k = int(4 * v)
        if k:
            cr = np.roll(cr, k, axis=1)
            cb = np.roll(cb, k, axis=1)
        ox, oy = int(self.rng.integers(0, 64)), int(self.rng.integers(0, 64))
        y = cv2.add(y.astype(np.float32), self.grain[oy : oy + H, ox : ox + W] * v)
        y = np.clip(y, 0, 255).astype(np.uint8)
        out = cv2.cvtColor(cv2.merge([y, cr, cb]), cv2.COLOR_YCrCb2BGR)
        # Tracking band moving down.
        by = int((t * 260) % (H + 120)) - 60
        for r in range(max(0, by), min(H, by + 34)):
            out[r] = np.roll(out[r], int(self.rng.normal(0, 14 * v)), axis=0)
        if 0 <= by < H:
            band = out[max(0, by) : min(H, by + 34)]
            speck = (self.rng.random(band.shape[:2]) > 0.985)[..., None] * 200
            out[max(0, by) : min(H, by + 34)] = np.clip(band.astype(np.int16) + speck, 0, 255).astype(np.uint8)
        # Head-switching noise at the bottom.
        hs = max(6, H // 70)
        out[H - hs :] = np.roll(out[H - hs :], int(18 * v), axis=1)
        out = cv2.addWeighted(img, 1 - v, out, v, 0) if v < 0.99 else out
        return out

    def _osd(self, out, label: str, opacity: float):
        if opacity <= 0.01:
            return
        H, W = out.shape[:2]
        px = int(H * 0.055)
        x, y = int(W * 0.05), int(H * 0.1)
        # Deck icon drawn by hand (no Unicode symbols).
        ic = np.zeros((px, int(px * 1.6)), np.float32)
        s = px - 6
        if label == "REW":
            for o in (0, s // 2 + 2):
                cv2.fillConvexPoly(ic, np.array([[o + s // 2, 3], [o, 3 + s // 2], [o + s // 2, 3 + s]], np.int32), 1.0, cv2.LINE_AA)
        elif label == "PLAY":
            cv2.fillConvexPoly(ic, np.array([[2, 3], [2 + int(s * 0.85), 3 + s // 2], [2, 3 + s]], np.int32), 1.0, cv2.LINE_AA)
        else:
            cv2.rectangle(ic, (3, 5), (3 + s - 4, 5 + s - 4), 1.0, -1)
        paste(out, ic, x + 3, y - px // 2 + 3, (0, 0, 0), 0.7 * opacity)
        paste(out, ic, x, y - px // 2, (245, 245, 245), opacity)
        text(out, label, px, x + int(px * 1.7), y, (245, 245, 245), opacity, family="Consolas", shadow=3, align="left")
        secs = max(0, 754 - int(self.t * 240)) if label == "REW" else 754 + int(self.t)
        tc = f"SP {secs // 3600}:{(secs // 60) % 60:02d}:{secs % 60:02d}"
        text(out, tc, int(px * 0.8), int(W * 0.7), int(H * 0.9), (245, 245, 245), opacity, family="Consolas", shadow=3, align="left")

    def draw(self, frame, mask, bg, dt, p):
        H, W = mask.shape
        if self.mode is None:
            if not self.away:
                return bg
            tg = self.t - self.duration
            v = 1.0 - float(smooth(0.6, 1.4, tg))
            if v <= 0.01:
                return bg
            out = self._vhs(bg, v)
            out = out.copy() if out is bg else out
            self._osd(out, "STOP", 1.0 - float(smooth(0.8, 1.2, tg)))
            return out
        pe = p if self.mode == "out" else 1.0 - p
        q = float(smooth(0.12, 0.82, pe))
        q = np.floor(q * 16) / 16  # in jerks, like a tape rewinding
        out = bg.copy()
        for lag, a in ((2, 0.22), (1, 0.38), (0, 1.0)):  # echoes of the previous positions
            qq = max(0.0, q - lag / 16)
            if lag and qq <= 0:
                continue
            dx = self.dir * W * 1.0 * qq**1.3
            dy = float(self.rng.normal(0, 3)) if q > 0 else 0.0
            M = np.float32([[1, 0, dx], [0, 1, dy]])
            pf = cv2.warpAffine(frame, M, (W, H)) if (dx or dy) else frame
            pm = cv2.warpAffine(mask, M, (W, H)) if (dx or dy) else mask
            out = blend(out, pf, pm * a)
        if self.mode == "out":
            v = float(smooth(0.0, 0.08, pe))
            out = self._vhs(out, v)
            self._osd(out, "REW" if pe < 0.86 else "STOP", v)
        else:
            v = 1.0 - float(smooth(0.85, 1.0, p))
            out = self._vhs(out, v)
            self._osd(out, "PLAY", v)
        return out
