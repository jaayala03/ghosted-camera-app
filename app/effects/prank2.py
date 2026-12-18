"""More video call pranks.

- Security loop: the last seconds of you are replayed in a seamless loop, so you can leave
  while the call still sees you there, nodding along.
- Worst-face freeze: the image "freezes" on the most awkward frame of the last seconds
  (mid-blink or mid-movement), then you're gone as if the connection dropped.
- Fake camera off: a "camera battery low" notice, a flicker, and the camera turns off.
- Clones: you split into three copies of yourself that leave in different directions.
- Tiny: you shrink to the size of an ant, keep talking for a moment, and hop away.

Effects with `needs_history = True` receive `history`: a list of (timestamp, JPEG bytes)
of the last seconds of the output, recorded by the engine while you were live.
"""
from __future__ import annotations

import threading

import cv2
import numpy as np

from ..i18n import register, tr
from .base import Effect, blend, person_box, smooth
from .overlay import box, composite, paste, pixelate, text
from .prank import LagEffect, _full, _pill

register({
    "Camera battery low": "Batería de la cámara baja",
    "Camera is off": "La cámara está apagada",
})


def _decode(buf: bytes) -> np.ndarray:
    return cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR)


def _shift(frame, mask, dx: float, dy: float, s: float = 1.0, ax: float = 0.0, ay: float = 0.0):
    """Moves (and scales around (ax, ay)) the frame and its mask."""
    H, W = mask.shape
    M = np.float32([[s, 0, ax - s * ax + dx], [0, s, ay - s * ay + dy]])
    return (cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR),
            cv2.warpAffine(mask, M, (W, H), flags=cv2.INTER_LINEAR))


# ====================================================================== security loop
class LoopEffect(Effect):
    key = "loop"
    needs_history = True
    XFADE = 0.5  # seconds of crossfade where the loop wraps around

    roi_for = staticmethod(_full)

    def __init__(self) -> None:
        super().__init__()
        self.history: list[tuple[float, bytes]] = []
        self._cache: dict[int, np.ndarray] = {}

    def on_start(self, mask):
        h = self.history
        if len(h) >= 2:
            span = max(1e-3, h[-1][0] - h[0][0])
            self.fps = (len(h) - 1) / span
        else:
            self.fps = 30.0
        self.n = len(h)
        self.x = int(min(self.XFADE * self.fps, self.n // 4))
        self.cycle = max(1, self.n - self.x)
        if self.mode == "out" or not hasattr(self, "t_loop"):
            self.t_loop = 0.0  # time inside the loop (keeps running while you are away)

    def _frame(self, i: int) -> np.ndarray:
        img = self._cache.get(i)
        if img is None:
            if len(self._cache) > 48:
                self._cache.clear()
            img = self._cache[i] = _decode(self.history[i][1])
        return img

    def _loop(self, shape) -> np.ndarray | None:
        if self.n < 2:
            return self._frame(0) if self.n else None
        i = int(self.t_loop * self.fps) % self.cycle
        a = self._frame(i)
        if i < self.x:  # wrap: the end of the clip fades into its start, so there is no cut
            w = (i + 1) / (self.x + 1)
            a = cv2.addWeighted(self._frame(self.cycle + i), 1 - w, a, w, 0)
        if a.shape[:2] != shape:
            a = cv2.resize(a, (shape[1], shape[0]))
        return a

    def draw(self, frame, mask, bg, dt, p):
        self.t_loop += dt
        loop = self._loop(mask.shape)
        live = composite(frame, mask, bg)
        if loop is None:
            return bg if self.mode is None else live
        if self.mode is None:
            return loop if self.away else bg
        w = float(smooth(0.0, 1.0, p))
        if self.mode == "out":
            return cv2.addWeighted(live, 1 - w, loop, w, 0)
        return cv2.addWeighted(loop, 1 - w, live, w, 0)


# ====================================================================== worst-face freeze
class AwkwardEffect(LagEffect):
    key = "awkward"
    needs_history = True

    def __init__(self) -> None:
        super().__init__()
        self.history: list[tuple[float, bytes]] = []
        self.chosen: np.ndarray | None = None

    def on_start(self, mask):
        super().on_start(mask)
        self.chosen = None
        if self.mode == "out" and self.history:
            threading.Thread(target=self._pick, daemon=True).start()

    def _pick(self) -> None:
        """Scores the recent frames and keeps the most awkward one (blink, motion blur, mid-movement)."""
        try:
            hist = self.history[-90:][::3]
            face_c = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            eye_c = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
            prev = None
            rows = []
            for i, (_, buf) in enumerate(hist):
                img = _decode(buf)
                small = cv2.resize(img, (480, int(480 * img.shape[0] / img.shape[1])), interpolation=cv2.INTER_AREA)
                g = cv2.equalizeHist(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
                faces = face_c.detectMultiScale(g, 1.15, 5, minSize=(50, 50))
                blink, sharp, motion = 0.0, 0.0, 0.0
                if len(faces):
                    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                    roi = g[y : y + int(h * 0.55), x : x + w]
                    eyes = eye_c.detectMultiScale(roi, 1.1, 6, minSize=(w // 10, w // 10))
                    blink = 1.0 if len(eyes) == 0 else (0.4 if len(eyes) == 1 else 0.0)
                    face = g[y : y + h, x : x + w]
                    sharp = float(cv2.Laplacian(face, cv2.CV_32F).var())
                    if prev is not None:
                        motion = float(cv2.absdiff(cv2.resize(face, (64, 64)), cv2.resize(prev, (64, 64))).mean())
                    prev = face
                rows.append((i, len(faces) > 0, blink, sharp, motion, img))
            with_face = [r for r in rows if r[1]] or rows
            sh = np.array([r[3] for r in with_face], np.float32)
            mo = np.array([r[4] for r in with_face], np.float32)
            blur = 1 - (sh - sh.min()) / max(1e-3, np.ptp(sh))
            move = (mo - mo.min()) / max(1e-3, np.ptp(mo))
            score = [2.0 * r[2] + 0.8 * b + 1.0 * m for r, b, m in zip(with_face, blur, move)]
            self.chosen = with_face[int(np.argmax(score))][5]
        except Exception:  # noqa: BLE001
            self.chosen = _decode(self.history[-1][1])

    def draw(self, frame, mask, bg, dt, p):
        if self.mode != "out":
            return super().draw(frame, mask, bg, dt, p)
        live = composite(frame, mask, bg)
        if p < 0.12 or self.chosen is None:
            if p >= 0.6 and self.chosen is None:  # scoring too slow: fall back to the last frame
                self.chosen = self._stutter(live, 99.0)
            return self._stutter(live, 0.25).copy()
        held = self.chosen
        if held.shape[:2] != mask.shape:
            held = cv2.resize(held, (mask.shape[1], mask.shape[0]))
        if p < 0.68:  # frozen on the awkward face, sharp: that is the joke
            out = pixelate(held, 2 if p > 0.6 else 1).copy()
            _pill(out, tr("Your connection is unstable"), float(smooth(0.2, 0.26, p)))
            return out
        q = 1.0 - float(smooth(0.72, 0.97, p))
        out = pixelate(bg, self.BLOCKS[min(5, int(q * 5.99))]).copy()
        _pill(out, tr("Reconnecting…"), 1.0)
        return out


# ====================================================================== fake camera off
class CameraOffEffect(Effect):
    key = "camoff"

    roi_for = staticmethod(_full)

    @staticmethod
    def _off(shape) -> np.ndarray:
        H, W = shape
        out = np.full((H, W, 3), (36, 33, 32), np.uint8)
        r = int(H * 0.16)
        cx, cy = W // 2, int(H * 0.46)
        cv2.circle(out, (cx, cy), r, (120, 96, 84), -1, cv2.LINE_AA)
        # Generic avatar silhouette: head and shoulders, clipped to the circle.
        av = np.zeros((H, W), np.uint8)
        cv2.circle(av, (cx, cy - int(r * 0.22)), int(r * 0.36), 255, -1, cv2.LINE_AA)
        cv2.ellipse(av, (cx, cy + int(r * 0.78)), (int(r * 0.68), int(r * 0.6)), 0, 0, 360, 255, -1, cv2.LINE_AA)
        clip = np.zeros((H, W), np.uint8)
        cv2.circle(clip, (cx, cy), r - 1, 255, -1, cv2.LINE_AA)
        a = (cv2.min(av, clip).astype(np.float32) / 255.0)
        paste(out, a, 0, 0, (205, 190, 182), 1.0)
        text(out, tr("Camera is off"), int(H * 0.035), cx, cy + r + int(H * 0.07), (200, 200, 205), 0.9, bold=False)
        return out

    def _toast(self, out, opacity: float) -> None:
        if opacity <= 0.01:
            return
        H, W = out.shape[:2]
        px = int(np.clip(H * 0.032, 13, 26))
        msg = tr("Camera battery low")
        from .overlay import text_mask

        tw = text_mask(msg, px, "Segoe UI", False, 1, False).shape[1]
        bw, bh = int(px * 1.9), int(px * 0.95)
        x1, y0 = W - 22, 22
        x0, y1 = x1 - (tw + bw + int(px * 2.6)), y0 + int(px * 2.3)
        box(out, x0, y0, x1, y1, (32, 30, 28), 0.88 * opacity, radius=int(px * 0.6))
        # Battery icon drawn with cv2: outline, nub and a nearly empty red level.
        bx, by = x0 + int(px * 0.9), (y0 + y1) // 2 - bh // 2
        icon = out.copy()
        cv2.rectangle(icon, (bx, by), (bx + bw, by + bh), (235, 235, 235), 2, cv2.LINE_AA)
        cv2.rectangle(icon, (bx + bw + 1, by + bh // 3), (bx + bw + 4, by + bh - bh // 3), (235, 235, 235), -1)
        blink = 0.5 + 0.5 * np.cos(self.t * 9)
        cv2.rectangle(icon, (bx + 3, by + 3), (bx + 3 + max(2, bw // 7), by + bh - 3), (60, 60, 235), -1)
        cv2.addWeighted(icon, opacity * (0.7 + 0.3 * blink), out, 1 - opacity * (0.7 + 0.3 * blink), 0, dst=out)
        text(out, msg, px, bx + bw + int(px * 0.9), (y0 + y1) // 2, (235, 235, 235), opacity, bold=False, align="left")

    def draw(self, frame, mask, bg, dt, p):
        off = getattr(self, "_off_img", None)
        if off is None or off.shape[:2] != mask.shape:
            off = self._off_img = self._off(mask.shape)
        if self.mode is None:
            return off if self.away else bg
        live = composite(frame, mask, bg)
        if self.mode == "out":
            if p < 0.55:
                out = live.copy()
                self._toast(out, float(smooth(0.05, 0.12, p)))
                return out
            if p < 0.72:  # the camera flickers before turning off
                k = int((p - 0.55) * 60)
                dim = (0.15, 0.9, 0.05, 0.6, 0.0)[k % 5]
                return cv2.convertScaleAbs(live, alpha=dim)
            if p < 0.8:
                return np.zeros_like(live)
            return cv2.addWeighted(np.zeros_like(off), 1 - float(smooth(0.8, 0.9, p)), off, float(smooth(0.8, 0.9, p)), 0)
        # Coming back: the camera turns on (black, then the image fades in).
        if p < 0.25:
            return off
        if p < 0.4:
            return np.zeros_like(live)
        return cv2.convertScaleAbs(live, alpha=float(smooth(0.4, 0.85, p)))


# ====================================================================== clones
class ClonesEffect(Effect):
    key = "clones"

    roi_for = staticmethod(_full)

    def on_start(self, mask):
        H, W = mask.shape
        b = person_box(mask, 0.4)
        self.pw = (b[3] - b[2]) if b else W * 0.4
        self.cx = b[4] if b else W / 2

    def draw(self, frame, mask, bg, dt, p):
        H, W = mask.shape
        if self.mode is None:
            return bg
        pe = p if self.mode == "out" else 1.0 - p
        spread = float(np.clip(self.pw * 0.75, W * 0.2, W * 0.34))
        split = float(smooth(0.0, 0.28, pe))
        out = bg.copy()
        far = W + self.pw
        # (offset x, offset y, opacity) of each copy; the center one is "you".
        left_run = float(smooth(0.45, 0.72, pe)) ** 2
        right_run = float(smooth(0.52, 0.8, pe)) ** 2
        mid_run = float(smooth(0.68, 0.98, pe)) ** 2
        copies = [
            (-spread * split - far * left_run, 0.0, split, -1, left_run),
            (spread * split + far * right_run, 0.0, split, 1, right_run),
            (0.0, H * 1.1 * mid_run, 1.0, 0, mid_run),
        ]
        for dx, dy, op, direction, run in copies:
            if op <= 0.01:
                continue
            # Speed echoes when running.
            if run > 0.02 and direction:
                for k, a in ((2, 0.18), (1, 0.32)):
                    f, m = _shift(frame, mask, dx - direction * k * 46 * min(1, run * 4), dy)
                    out = blend(out, f, m * (op * a))
            f, m = _shift(frame, mask, dx, dy)
            out = blend(out, f, m * op)
        return out


# ====================================================================== tiny
class TinyEffect(Effect):
    key = "tiny"
    SMALL = 0.3

    roi_for = staticmethod(_full)

    def on_start(self, mask):
        H, W = mask.shape
        b = person_box(mask, 0.4)
        self.cx = b[4] if b else W / 2
        self.bottom = float(min(H, b[1] + 2)) if b else float(H)
        self.ph = float(b[1] - b[0]) if b else H * 0.7
        self.dir = -1 if self.cx < W / 2 else 1

    def _scale(self, pe: float) -> float:
        q = float(np.clip(pe / 0.3, 0, 1))
        back = 1.70158
        e = 1 + (back + 1) * (q - 1) ** 3 + back * (q - 1) ** 2  # ease-out-back: a tiny undershoot
        return 1.0 - (1.0 - self.SMALL) * e

    def draw(self, frame, mask, bg, dt, p):
        H, W = mask.shape
        if self.mode is None:
            return bg
        pe = p if self.mode == "out" else 1.0 - p
        s = self._scale(pe)
        # Hops toward the nearer edge in the last part.
        hop = float(np.clip((pe - 0.72) / 0.28, 0, 1))
        dist = (W / 2 + abs(self.cx - W / 2) + self.ph * self.SMALL) * self.dir
        dx = dist * hop
        n = 3
        ph = (hop * n) % 1.0 if hop < 1 else 0.0
        dy = -4 * ph * (1 - ph) * H * 0.12 if hop > 0 else 0.0
        f, m = _shift(frame, mask, dx, dy, s, self.cx, self.bottom)
        out = blend(bg, f, m)
        if pe < 0.3 and pe > 0.02:  # small "pop" flash while shrinking
            a = (1 - abs(pe - 0.16) / 0.14) * 0.35
            if a > 0:
                ring = np.zeros((H, W), np.float32)
                cv2.circle(ring, (int(self.cx), int(self.bottom - self.ph * s * 0.5)), int(self.ph * s * 0.7), 1.0, 6, cv2.LINE_AA)
                paste(out, cv2.GaussianBlur(ring, (0, 0), 4), 0, 0, (255, 255, 255), a)
        return out
