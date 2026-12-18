"""Shard effects.

- Eliminated: impact and you break into shards; "You were eliminated" notice. Coming back, you respawn as a hologram.
- Block break: you crack and burst into little cubes.
- Frozen: ice covers you from the bottom up, cracks, and you shatter into crystals.
"""
from __future__ import annotations

import cv2
import numpy as np

from ..i18n import register, tr
from .base import Effect, blend, glow, person_box, smooth
from .overlay import Shards, box, noise, paste, text, text_mask

register({
    "ELIMINATED": "ELIMINADO",
    "You were eliminated": "Has sido eliminado",
    "2 players left": "Quedan 2 jugadores",
    "Back in the game": "De vuelta en la partida",
    "Respawning…": "Reapareciendo…",
})


def _cracks(mask: np.ndarray, rng, n: int, step: float, steps: int = 16) -> list[np.ndarray]:
    """Cracks: random paths with branches inside the silhouette."""
    ys, xs = np.nonzero(mask > 0.6)
    out: list[np.ndarray] = []
    if not len(ys):
        return out
    for _ in range(n):
        i = int(rng.integers(0, len(ys)))
        p = np.array([xs[i], ys[i]], np.float32)
        ang = rng.uniform(0, 2 * np.pi)
        pts = [p.copy()]
        for _s in range(steps):
            ang += rng.normal(0, 0.55)
            p = p + np.array([np.cos(ang), np.sin(ang)], np.float32) * step * rng.uniform(0.6, 1.3)
            pts.append(p.copy())
            if rng.random() < 0.12:  # branch
                q, a2 = p.copy(), ang + rng.choice((-1, 1)) * rng.uniform(0.6, 1.2)
                br = [q.copy()]
                for _b in range(int(rng.integers(3, 7))):
                    a2 += rng.normal(0, 0.5)
                    q = q + np.array([np.cos(a2), np.sin(a2)], np.float32) * step * 0.8
                    br.append(q.copy())
                out.append(np.array(br, np.int32))
        out.insert(0, np.array(pts, np.int32))
    return out


def _draw_cracks(img, cracks, frac: float, color, thick: int = 2, light=None):
    for c in cracks:
        k = int(round(len(c) * frac))
        if k >= 2:
            if light is not None:
                cv2.polylines(img, [c[:k] + 1], False, light, thick, cv2.LINE_AA)
            cv2.polylines(img, [c[:k]], False, color, thick, cv2.LINE_AA)
    return img


# ====================================================================== eliminated
class EliminatedEffect(Effect):
    key = "eliminated"
    name = "Eliminado"
    BREAK = 0.14

    def roi_for(self, mask):
        H, W = mask.shape
        return 0, H, 0, W

    def on_start(self, mask):
        H, W = mask.shape
        b = person_box(mask, 0.4)
        if b is None:
            b = (int(H * 0.3), H - 1, int(W * 0.35), int(W * 0.65), W / 2)
        self.box = b
        self.shards = None
        self.yy = np.arange(H, dtype=np.float32)[:, None]

    def _build(self, frame, mask):
        top, bottom, left, right, cx = self.box
        ph = max(40, bottom - top)
        cy = top + ph * 0.4
        sh = Shards(frame, mask, self.rng, cell=int(np.clip(ph / 9, 24, 70)), tri=True, max_pieces=200)
        rng = self.rng
        d = sh.center - np.array([cx, cy], np.float32)
        dist = np.linalg.norm(d, axis=1) + 1e-3
        dirs = d / dist[:, None]
        sp = rng.uniform(280, 700, sh.n).astype(np.float32)
        sh.vel = dirs * sp[:, None] + np.array([0, -160], np.float32)
        sh.spin = rng.uniform(-420, 420, sh.n).astype(np.float32)
        sh.delay = (dist / dist.max() * 0.08).astype(np.float32)
        sh.life = rng.uniform(0.5, 0.95, sh.n).astype(np.float32)
        cyan = np.array([255, 235, 120], np.float32)
        sh.tint(lambda pc: np.clip(pc.astype(np.float32) * 0.75 + cyan * 0.25, 0, 255).astype(np.uint8))
        self.shards = sh

    def _feed(self, out, label: str, sub: str | None, opacity: float, accent=(70, 70, 235), icon: str = "x"):
        if opacity <= 0.01:
            return
        H, W = out.shape[:2]
        px = int(np.clip(H * 0.032, 14, 30))
        a = text_mask(label, px, "Segoe UI", True, 1, False)
        tw = a.shape[1] + 2 * px + px
        bh = int(px * (3.4 if sub else 2.2))
        x1 = W - 24
        x0 = x1 - tw - 24
        slide = int((1.0 - opacity) * 60)
        x0 += slide
        x1 += slide
        y0 = 24
        box(out, x0, y0, x1, y0 + bh, (18, 16, 22), 0.78 * opacity, radius=8)
        box(out, x0, y0, x0 + 6, y0 + bh, accent, opacity, radius=3)
        # Icon drawn by hand (Unicode symbols make Qt search fonts, which is slow).
        ic = np.zeros((px, px), np.float32)
        q = max(2, px // 5)
        if icon == "x":
            cv2.line(ic, (q, q), (px - q, px - q), 1.0, max(2, px // 7), cv2.LINE_AA)
            cv2.line(ic, (px - q, q), (q, px - q), 1.0, max(2, px // 7), cv2.LINE_AA)
        else:
            cv2.ellipse(ic, (px // 2, px // 2), (px // 2 - q // 2, px // 2 - q // 2), 0, 40, 330, 1.0, max(2, px // 7), cv2.LINE_AA)
        paste(out, ic, x0 + 20, y0 + int(px * 1.1) - px // 2, accent, opacity)
        text(out, label, px, x0 + 20 + int(px * 1.4), y0 + int(px * 1.1), (245, 245, 245), opacity, align="left")
        if sub:
            text(out, sub, int(px * 0.8), x0 + 20 + int(px * 1.4), y0 + int(px * 2.4), (170, 170, 180), opacity, bold=False, align="left")

    def draw(self, frame, mask, bg, dt, p):
        H, W = mask.shape
        if self.mode is None:  # away: the notice stays for a while and goes
            if not self.away:
                return bg
            tg = self.t - self.duration
            op = 1.0 - float(smooth(6.0, 6.6, tg))
            if op <= 0.01:
                return bg
            out = bg.copy()
            self._feed(out, tr("You were eliminated"), tr("2 players left"), op)
            return out
        if self.mode == "in":
            return self._respawn(frame, mask, bg, p)
        pe = p
        out = bg.copy()
        top, bottom, left, right, cx = self.box
        if pe < self.BREAK:  # impact: white flash
            k = float(smooth(0.0, self.BREAK, pe))
            hit = cv2.addWeighted(frame, 1 - 0.65 * k, np.full_like(frame, 255), 0.65 * k, 0)
            out = blend(out, hit, mask)
        else:
            if self.shards is None:
                self._build(frame, mask)
            ts = (pe - self.BREAK) * self.duration
            layer = np.zeros_like(out)
            self.shards.render(layer, ts, gravity=700, fade_from=0.35, shrink=0.35)
            out = self._over(out, layer)
            out = cv2.add(out, glow(layer, 4.0, 0.6))
            # Shockwave.
            r = int((pe - self.BREAK) * self.duration * 1400)
            ring = float(1.0 - smooth(self.BREAK, self.BREAK + 0.2, pe))
            if ring > 0.01:
                rl = np.zeros_like(out)
                cv2.circle(rl, (int(cx), int(top + (bottom - top) * 0.4)), r, (255, 240, 200), 6, cv2.LINE_AA)
                out = cv2.add(out, cv2.convertScaleAbs(glow(rl, 3.0, 2.0), alpha=ring))
        op = float(smooth(0.25, 0.35, pe) * (1.0 - smooth(0.8, 0.95, pe)))
        text(out, tr("ELIMINATED"), int(H * 0.11), W // 2, int(H * 0.3), (60, 60, 240), op, italic=True, stroke=4,
             stroke_color=(20, 20, 20))
        self._feed(out, tr("You were eliminated"), tr("2 players left"), float(smooth(0.5, 0.62, pe)))
        return out

    @staticmethod
    def _over(out, layer):
        g = cv2.cvtColor(layer, cv2.COLOR_BGR2GRAY)
        m = cv2.GaussianBlur((g > 0).astype(np.float32), (3, 3), 0)
        return blend(out, layer, m)

    def _respawn(self, frame, mask, bg, p):
        H, W = mask.shape
        top, bottom, left, right, cx = self.box
        b = person_box(mask, 0.4)
        if b is not None:
            top, bottom, left, right, cx = b
        span = (bottom - top) + 60
        yr = bottom + 20 - span * float(smooth(0.05, 0.62, p))
        reveal = np.clip((self.yy - yr) / 8.0, 0, 1)
        holo_k = 1.0 - float(smooth(0.6, 0.95, p))
        person = frame
        if holo_k > 0:
            g = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            holo = cv2.addWeighted(g, 0.6, np.full_like(frame, (255, 200, 60)), 0.4, 20)
            holo[::3] = (holo[::3] * 0.55).astype(np.uint8)
            person = cv2.addWeighted(frame, 1 - holo_k, holo, holo_k, 0)
        flick = 1.0 if holo_k < 0.3 else float(self.rng.uniform(0.75, 1.0))
        out = blend(bg, person, mask * reveal * flick)
        # Scanline.
        if p < 0.66:
            band = np.exp(-((self.yy - yr) / 5.0) ** 2).astype(np.float32)
            x0, x1 = int(max(0, left - 40)), int(min(W, right + 40))
            line = np.zeros_like(out)
            line[:, x0:x1] = (255, 230, 120)
            out = cv2.add(out, (line * band[..., None]).astype(np.uint8))
        self._feed(out, tr("Back in the game"), None, float(smooth(0.05, 0.15, p) * (1 - smooth(0.85, 1.0, p))),
                   accent=(120, 220, 60), icon="back")
        return out


# ====================================================================== block break
class BlockBreakEffect(Effect):
    key = "blockbreak"
    name = "Bloque roto"
    pad_x = 0.7
    pad_top = 0.5
    BREAK = 0.45

    def on_start(self, mask):
        h, w = mask.shape
        b = person_box(mask, 0.4)
        ph = (b[1] - b[0]) if b else h * 0.6
        self.ph = ph
        self.cx = b[4] if b else w / 2
        self.cracks = _cracks(mask, self.rng, 9, ph / 20, 16)
        self.shards = None

    def _build(self, img, mask):
        sh = Shards(img, mask, self.rng, cell=int(np.clip(self.ph / 11, 16, 46)), tri=False, max_pieces=220)
        rng = self.rng
        vx = (sh.center[:, 0] - self.cx) * rng.uniform(1.0, 3.0, sh.n) + rng.normal(0, 90, sh.n)
        vy = -rng.uniform(150, 560, sh.n)
        sh.vel = np.stack([vx, vy], 1).astype(np.float32)
        sh.spin = rng.uniform(-140, 140, sh.n).astype(np.float32)
        sh.delay = rng.uniform(0, 0.08, sh.n).astype(np.float32)
        sh.life = rng.uniform(0.55, 1.0, sh.n).astype(np.float32)

        def bevel(pc):  # top face lit, bottom in shadow: little cube look
            f = pc.astype(np.float32)
            s = f.shape[0]
            e = max(2, s // 7)
            q = (s - int(s / 1.42)) // 2  # the piece is centered on a larger canvas
            f[q : q + e] += 55
            f[s - q - e : s - q] *= 0.6
            return np.clip(f, 0, 255).astype(np.uint8)

        sh.tint(bevel)
        self.shards = sh

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        pe = p if self.mode == "out" else 1.0 - p
        if pe < self.BREAK:
            k = float(smooth(0.05, self.BREAK, pe))
            amp = 4.0 * k
            M = np.float32([[1, 0, self.rng.normal(0, amp)], [0, 1, self.rng.normal(0, amp * 0.5)]])
            person = cv2.warpAffine(frame, M, (frame.shape[1], frame.shape[0]), borderMode=cv2.BORDER_REPLICATE)
            pm = cv2.warpAffine(mask, M, (mask.shape[1], mask.shape[0]))
            person = person.copy()
            _draw_cracks(person, self.cracks, k, (15, 15, 18), 3, light=(200, 200, 200))
            return blend(bg, person, pm)
        if self.shards is None:
            img = frame.copy()
            _draw_cracks(img, self.cracks, 1.0, (15, 15, 18), 3, light=(200, 200, 200))
            self._build(img, mask)
        out = bg.copy()
        self.shards.render(out, (pe - self.BREAK) * self.duration, gravity=1500, fade_from=0.6, shrink=0.45)
        return out


# ====================================================================== frozen
class FreezeEffect(Effect):
    key = "freeze"
    name = "Congelado"
    pad_x = 0.55
    pad_top = 0.25
    ICE_END = 0.5
    BREAK = 0.62

    def on_start(self, mask):
        h, w = mask.shape
        b = person_box(mask, 0.4)
        if b is None:
            b = (int(h * 0.3), h - 1, int(w * 0.3), int(w * 0.7), w / 2)
        top, bottom, _, _, cx = b
        ph = max(40, bottom - top)
        self.ph = ph
        self.cx = cx
        yy = np.arange(h, dtype=np.float32)[:, None]
        n = noise(h, w, self.rng, scale=max(8, int(ph / 8)))
        self.field = np.clip((bottom - yy) / ph, 0, 1) * 0.8 + n * 0.25
        frost = noise(h, w, self.rng, scale=6, octaves=2)
        # Fixed part of the ice (tint, frost and highlights), split into +/- to add with saturation.
        const = np.array([255, 228, 175], np.float32) * 0.45 + ((frost - 0.5) * 70 + np.where(frost > 0.82, 50, 0))[..., None]
        self.ice_pos = np.clip(const, 0, 255).astype(np.uint8)
        self.ice_neg = np.clip(-const, 0, 255).astype(np.uint8)
        self.cracks = _cracks(mask, self.rng, 7, ph / 20, 14)
        self.shards = None

    def _ice(self, frame):
        g = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        return cv2.subtract(cv2.add(cv2.convertScaleAbs(g, alpha=0.55), self.ice_pos), self.ice_neg)

    def _build(self, img, mask):
        sh = Shards(img, mask, self.rng, cell=int(np.clip(self.ph / 9, 22, 60)), tri=True, max_pieces=200)
        rng = self.rng
        vx = (sh.center[:, 0] - self.cx) * rng.uniform(0.6, 1.8, sh.n) + rng.normal(0, 60, sh.n)
        vy = rng.uniform(-220, 40, sh.n)
        sh.vel = np.stack([vx, vy], 1).astype(np.float32)
        sh.spin = rng.uniform(-260, 260, sh.n).astype(np.float32)
        sh.delay = rng.uniform(0, 0.06, sh.n).astype(np.float32)
        sh.life = rng.uniform(0.6, 1.1, sh.n).astype(np.float32)
        self.shards = sh

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        pe = p if self.mode == "out" else 1.0 - p
        if pe < self.BREAK:
            front = float(smooth(0.0, self.ICE_END, pe)) * 1.35
            iced = np.clip((front - self.field) / 0.08, 0, 1)
            ice = self._ice(frame)
            person = blend(frame, ice, iced)
            rim = (np.exp(-((front - self.field) / 0.025) ** 2) * (front < 1.3)).astype(np.float32)
            person = cv2.add(person, (rim[..., None] * np.array([120, 110, 90], np.float32)).astype(np.uint8))
            k = float(smooth(self.ICE_END, self.BREAK - 0.02, pe))
            if k > 0:
                person = _draw_cracks(person.copy(), self.cracks, k, (255, 255, 255), 2)
            out = blend(bg, person, mask)
            fl = float(smooth(self.BREAK - 0.04, self.BREAK, pe))
            if fl > 0:
                out = cv2.addWeighted(out, 1 - 0.5 * fl, np.full_like(out, 255), 0.5 * fl, 0)
            return out
        if self.shards is None:
            img = _draw_cracks(self._ice(frame), self.cracks, 1.0, (255, 255, 255), 2)
            self._build(img, mask)
        out = bg.copy()
        layer = np.zeros_like(out)
        self.shards.render(out, (pe - self.BREAK) * self.duration, gravity=1700, fade_from=0.6, shrink=0.25)
        # Sparkles on the crystals.
        ts = (pe - self.BREAK) * self.duration
        sp = float(1.0 - smooth(0.0, 0.9, ts))
        if sp > 0.02:
            pts = self.shards.center[:: max(1, self.shards.n // 25)]
            for x, y in pts:
                x = int(x + self.rng.normal(0, 30))
                y = int(y + ts * 120 + self.rng.normal(0, 30))
                L = int(4 + 8 * sp)
                cv2.line(layer, (x - L, y), (x + L, y), (255, 255, 255), 1, cv2.LINE_AA)
                cv2.line(layer, (x, y - L), (x, y + L), (255, 255, 255), 1, cv2.LINE_AA)
            out = cv2.add(out, cv2.convertScaleAbs(layer, alpha=sp))
        return out
