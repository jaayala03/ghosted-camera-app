"""Movie-inspired effects (only the idea; no characters or brands).

- UFO abduction: a saucer comes down, its beam lifts you up and it leaves.
- Flash: a blinding flash and, when it clears, you're gone.
- Camouflage: you turn invisible, leaving only a distortion of the background.
- Fire trail: electric sparks, a flash, and you shoot off leaving two lines of fire.
- Burning photo: your silhouette burns from the edges with embers.
- Cartoon escape: you squash, stretch and zoom off leaving a dust cloud.
"""
from __future__ import annotations

import cv2
import numpy as np

from ..i18n import register, tr
from .base import Effect, blend, glow, person_box, smooth
from .overlay import composite, lightning, noise, paste_img, text

register({"ZOOM!": "¡ZAS!"})


def _full(mask):
    H, W = mask.shape
    return 0, H, 0, W


def _box_or_default(mask):
    H, W = mask.shape
    b = person_box(mask, 0.4)
    return b if b is not None else (int(H * 0.3), H - 1, int(W * 0.35), int(W * 0.65), W / 2)


# ====================================================================== UFO
class UfoEffect(Effect):
    key = "ufo"
    name = "Abducción OVNI"
    pad_x = 0.6
    BEAM = (200, 255, 215)  # BGR: greenish white

    def roi_for(self, mask):
        y0, y1, x0, x1 = super().roi_for(mask)
        return 0, y1, x0, x1  # up to the very top: the saucer comes down from there

    def on_start(self, mask):
        h, w = mask.shape
        top, bottom, left, right, cx = _box_or_default(mask)
        pw, ph = max(40, right - left), max(40, bottom - top)
        self.box = (top, bottom, left, right, cx)
        ws = int(np.clip(pw * 1.1, 180, min(460, w * 0.95)))
        self.ws, self.hs = ws, int(ws * 0.5)
        self.sx = cx
        self.sy = float(np.clip(top * 0.4, self.hs * 0.55, h * 0.22))
        self.sprite = self._saucer(ws, self.hs)
        # Beam cone.
        cone = np.zeros((h, w), np.float32)
        y_top = int(self.sy + self.hs * 0.2)
        tw, bw = ws * 0.2, pw * 0.52
        pts = np.array([[cx - tw, y_top], [cx + tw, y_top], [cx + bw, h], [cx - bw, h]], np.int32)
        cv2.fillConvexPoly(cone, pts, 1.0, cv2.LINE_AA)
        cone = cv2.GaussianBlur(cone, (0, 0), 10)
        yy = np.arange(h, dtype=np.float32)[:, None]
        cone *= 0.55 + 0.45 * np.clip(1 - (yy - y_top) / max(1, h - y_top), 0, 1)
        self.cone = cone
        self.y_top = y_top
        self.beam8 = np.clip(cone[..., None] * np.array(self.BEAM, np.float32) * 0.55, 0, 255).astype(np.uint8)
        self.ring_col = tuple(int(c * 0.45) for c in self.BEAM)

    @staticmethod
    def _saucer(ws, hs):
        img = np.zeros((hs, ws, 3), np.float32)
        a = np.zeros((hs, ws), np.float32)
        c = (ws // 2, int(hs * 0.58))
        # Dome.
        cv2.ellipse(img, (ws // 2, int(hs * 0.45)), (int(ws * 0.2), int(hs * 0.32)), 0, 180, 360, (245, 230, 170), -1, cv2.LINE_AA)
        cv2.ellipse(a, (ws // 2, int(hs * 0.45)), (int(ws * 0.2), int(hs * 0.32)), 0, 180, 360, 0.8, -1, cv2.LINE_AA)
        cv2.ellipse(img, (ws // 2 - int(ws * 0.06), int(hs * 0.3)), (int(ws * 0.05), int(hs * 0.08)), -20, 0, 360, (255, 255, 255), -1, cv2.LINE_AA)
        # Metal body.
        cv2.ellipse(img, c, (int(ws * 0.48), int(hs * 0.2)), 0, 0, 360, (120, 118, 125), -1, cv2.LINE_AA)
        cv2.ellipse(img, (c[0], c[1] - int(hs * 0.05)), (int(ws * 0.44), int(hs * 0.12)), 0, 0, 360, (200, 198, 205), -1, cv2.LINE_AA)
        cv2.ellipse(img, c, (int(ws * 0.48), int(hs * 0.2)), 0, 0, 360, (60, 60, 65), 2, cv2.LINE_AA)
        cv2.ellipse(a, c, (int(ws * 0.48), int(hs * 0.2)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
        cv2.ellipse(img, (c[0], c[1] + int(hs * 0.14)), (int(ws * 0.2), int(hs * 0.07)), 0, 0, 360, (80, 80, 90), -1, cv2.LINE_AA)
        cv2.ellipse(a, (c[0], c[1] + int(hs * 0.14)), (int(ws * 0.2), int(hs * 0.07)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
        return np.clip(img, 0, 255).astype(np.uint8), a

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        h, w = mask.shape
        pe = p if self.mode == "out" else 1.0 - p
        top, bottom, left, right, cx = self.box
        out = bg.copy()
        beam = float(smooth(0.14, 0.26, pe) * (1.0 - smooth(0.76, 0.86, pe))) * float(self.rng.uniform(0.85, 1.0))
        # Person rising and shrinking toward the saucer.
        q = float(smooth(0.28, 0.8, pe))
        if q < 0.999:
            cyp = top + (bottom - top) * 0.45
            s = 1.0 - 0.8 * q
            dy = -(cyp - self.y_top) * q**1.4
            ang = 12.0 * np.sin(self.t * 2.5) * q
            M = cv2.getRotationMatrix2D((cx, cyp), ang, s)
            M[1, 2] += dy
            pf = cv2.warpAffine(frame, M, (w, h))
            pm = cv2.warpAffine(mask, M, (w, h))
            k = 0.4 * float(smooth(0.3, 0.6, pe))
            if k > 0:
                pf = cv2.addWeighted(pf, 1 - k, np.full_like(pf, self.BEAM), k, 0)
            pm = pm * (1.0 - float(smooth(0.72, 0.8, pe)))
            out = blend(out, pf, pm)
        if beam > 0.01:
            layer = self.beam8.copy()
            # Rings moving up the beam.
            rings = layer
            span = h - self.y_top
            for i in range(5):
                f = (self.t * 0.7 + i / 5) % 1.0
                y = int(h - f * span)
                half = (self.ws * 0.2) + (1 - f) * ((right - left) * 0.52 - self.ws * 0.2)
                cv2.ellipse(rings, (int(cx), y), (int(half), int(max(3, half * 0.12))), 0, 0, 360, self.ring_col, 2, cv2.LINE_AA)
            out = cv2.add(out, cv2.convertScaleAbs(layer, alpha=beam))
        # Saucer: arrives, waits and leaves at full speed.
        arrive = float(smooth(0.0, 0.16, pe))
        leave = float(smooth(0.86, 0.98, pe)) ** 2
        sy = self.sy - (self.sy + self.hs) * (1 - arrive) - (self.sy + self.hs * 1.5) * leave
        sx = self.sx + 8 * np.sin(self.t * 3.0)
        if sy > -self.hs:
            img, a = self.sprite
            x0, y0 = int(sx - self.ws / 2), int(sy - self.hs / 2)
            paste_img(out, img, a, x0, y0)
            # Lights blinking around the rim.
            for i in range(7):
                ang = np.pi * (0.1 + 0.8 * i / 6)
                lx = int(sx - np.cos(ang) * self.ws * 0.4)
                ly = int(sy + self.hs * 0.08 + np.sin(ang) * self.hs * 0.06)
                on = (int(self.t * 8) + i) % 3 == 0
                col = (80, 230, 255) if on else (60, 90, 110)
                cv2.circle(out, (lx, ly), max(3, self.ws // 60), col, -1, cv2.LINE_AA)
        return out


# ====================================================================== flash
class FlashEffect(Effect):
    key = "flash"
    name = "Destello"
    SWAP = 0.24

    roi_for = staticmethod(_full)

    def on_start(self, mask):
        H, W = mask.shape
        top, bottom, left, right, cx = _box_or_default(mask)
        px, py = cx, top + (bottom - top) * 0.15
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        blob = np.exp(-(((xx - px) ** 2 + (yy - py) ** 2) / (2 * 38.0**2)))
        streak = np.exp(-((yy - py) ** 2) / (2 * 4.0**2)) * np.exp(-((xx - px) ** 2) / (2 * (W * 0.3) ** 2))
        self.point = np.clip(blob * 1.2 + streak * 0.9, 0, 1.5).astype(np.float32)

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        pe = p if self.mode == "out" else 1.0 - p
        out = composite(frame, mask, bg) if pe < self.SWAP else bg
        pg = float(smooth(0.0, 0.12, pe) * (1.0 - smooth(0.2, 0.3, pe)))
        if pg > 0.01:
            layer = (self.point[..., None] * np.array([255, 245, 235], np.float32) * pg)
            out = cv2.add(out, np.clip(layer, 0, 255).astype(np.uint8))
        wl = float(smooth(0.1, 0.22, pe)) * (1.0 - float(smooth(self.SWAP + 0.02, 0.95, pe)) ** 0.6)
        if wl > 0.003:
            out = cv2.addWeighted(out, 1 - wl, np.full_like(out, 255), wl, 0)
        return out


# ====================================================================== camouflage
class CloakEffect(Effect):
    key = "cloak"
    name = "Camuflaje invisible"
    pad_x = 0.3

    def on_start(self, mask):
        h, w = mask.shape
        b = person_box(mask, 0.4)
        ph = (b[1] - b[0]) if b else h * 0.6
        yy = np.arange(h, dtype=np.float32)[:, None] / max(1, h)
        self.field = noise(h, w, self.rng, scale=max(10, int(ph / 7))) * 0.6 + yy * 0.4
        # Refraction is computed at half resolution (the most expensive part of the effect).
        hs, ws = max(1, h // 2), max(1, w // 2)
        self.small = (ws, hs)
        self.xx, self.yy = np.meshgrid(np.arange(ws, dtype=np.float32), np.arange(hs, dtype=np.float32))
        self.row = np.arange(hs, dtype=np.float32)[:, None]
        self.col = np.arange(ws, dtype=np.float32)[None, :]

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        pe = p if self.mode == "out" else 1.0 - p
        front = float(smooth(0.04, 0.6, pe)) * 1.25
        act = np.clip((front - self.field) / 0.06, 0, 1)
        refr = 1.0 - float(smooth(0.72, 1.0, pe))
        out = bg
        if refr > 0.01:
            ws, hs = self.small
            m2 = cv2.resize(mask, (ws, hs), interpolation=cv2.INTER_AREA)
            b2 = cv2.resize(bg, (ws, hs), interpolation=cv2.INTER_AREA)
            mb = cv2.GaussianBlur(m2, (0, 0), 3)
            gx = cv2.Sobel(mb, cv2.CV_32F, 1, 0, ksize=3)
            gy = cv2.Sobel(mb, cv2.CV_32F, 0, 1, ksize=3)
            t = self.t
            wob_x = 4.0 * np.sin(self.row * 0.12 + t * 7.0) + 2.0 * np.sin(self.col * 0.09 - t * 4.0)
            wob_y = 3.0 * np.cos(self.col * 0.1 + t * 5.0)
            inside = np.clip(mb * 1.6, 0, 1)
            mx = self.xx + (gx * 45 + wob_x * inside) * refr
            my = self.yy + (gy * 45 + wob_y * inside) * refr
            ref = cv2.remap(b2, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            # "Lens" glow rippling inside the silhouette and a faint edge.
            shim = (0.5 + 0.5 * np.sin(self.row * 0.16 + self.col * 0.07 + t * 6.0)) * inside
            edge = np.clip(np.sqrt(gx * gx + gy * gy) * 1.6, 0, 1)
            light = (shim * 22 + edge * 70) * refr
            ref = cv2.add(ref, (light[..., None] * np.array([1.0, 1.0, 0.9], np.float32)).astype(np.uint8))
            ref = cv2.resize(ref, (bg.shape[1], bg.shape[0]), interpolation=cv2.INTER_LINEAR)
            out = blend(bg, ref, mask * act * refr)
        out = blend(out, frame, mask * (1.0 - act))
        band = (np.exp(-((front - self.field) / 0.02) ** 2) * mask * (front < 1.2)).astype(np.float32)
        if band.max() > 0.02:
            out = cv2.add(out, (band[..., None] * np.array([255, 190, 80], np.float32)).astype(np.uint8))
        return out


# ====================================================================== fire trail
class TimeTrailEffect(Effect):
    key = "timetrail"
    name = "Estela de fuego"
    GO = 0.38

    roi_for = staticmethod(_full)

    def on_start(self, mask):
        H, W = mask.shape
        top, bottom, left, right, cx = _box_or_default(mask)
        self.box = (top, bottom, left, right, cx)
        self.dir = 1 if cx < W / 2 else -1  # toward the far side: longer trail
        ys, xs = np.nonzero(cv2.Canny((mask > 0.5).astype(np.uint8) * 255, 50, 150))
        self.edge = np.stack([xs, ys], 1) if len(xs) else np.array([[int(cx), int(top)]])
        # Trails: two lines at the bottom, from the person's spot to the edge.
        y1, y2 = int(H * 0.86), int(H * 0.95)
        x_end = W + 60 if self.dir > 0 else -60
        tr_mask = np.zeros((H, W), np.float32)
        cv2.line(tr_mask, (int(cx), y1), (x_end, y1 - 6), 1.0, 9, cv2.LINE_AA)
        cv2.line(tr_mask, (int(cx), y2), (x_end, y2 + 6), 1.0, 13, cv2.LINE_AA)
        self.trail = cv2.GaussianBlur(tr_mask, (0, 0), 3)
        self.band = (max(0, y1 - 110), H)  # margin so the glow is not clipped
        self.fire = noise(H, W, self.rng, scale=10, octaves=2)
        self.xcol = np.arange(W, dtype=np.float32)[None, :]

    def _trails(self, out, life, reveal):
        if life <= 0.01:
            return out
        H, W = out.shape[:2]
        y0, y1 = self.band
        t = self.t
        shift = int(t * 140) % H
        n = np.roll(self.fire, -shift, axis=0)[y0:y1]
        cx = self.box[4]
        rev = np.clip(1.0 - (np.abs(self.xcol - cx) - reveal * W * 1.2) / 30.0, 0, 1)
        inten = self.trail[y0:y1] * (0.45 + 0.9 * n) * rev * life
        col = inten[..., None] * np.array([30, 120, 255], np.float32) + np.clip(inten - 0.6, 0, 1)[..., None] * np.array([180, 230, 255], np.float32) * 1.5
        layer = np.zeros((y1 - y0, W, 3), np.float32)
        layer += col
        lay8 = np.clip(layer, 0, 255).astype(np.uint8)
        out[y0:y1] = cv2.add(out[y0:y1], lay8)
        out[y0:y1] = cv2.add(out[y0:y1], glow(lay8, 5.0, 1.3))
        return out

    def draw(self, frame, mask, bg, dt, p):
        H, W = mask.shape
        top, bottom, left, right, cx = self.box
        if self.mode is None:
            if not self.away:
                return bg
            ts = self.t - self.GO * self.duration
            life = float(1.0 - smooth(2.5, 4.5, ts))
            return self._trails(bg.copy(), life, 1.0) if life > 0.01 else bg
        pe = p if self.mode == "out" else 1.0 - p
        out = bg.copy()
        # Person: bluish while charging, then stretched and launched.
        if pe < self.GO + 0.05:
            k = float(smooth(0.0, self.GO, pe))
            pf = cv2.addWeighted(frame, 1 - 0.35 * k, np.full_like(frame, (255, 200, 120)), 0.35 * k, 0)
            go = float(smooth(self.GO - 0.03, self.GO + 0.05, pe))
            if go > 0:
                sx = 1.0 + 3.0 * go
                ax = left if self.dir > 0 else right
                M = np.float32([[sx, 0, ax * (1 - sx) + self.dir * W * 0.5 * go], [0, 1, 0]])
                pf = cv2.warpAffine(pf, M, (W, H))
                pm = cv2.warpAffine(mask, M, (W, H)) * (1 - go)
            else:
                pm = mask
            out = blend(out, pf, pm)
            # Electric arcs.
            if k > 0.05 and go < 0.5:
                arcs = np.zeros_like(out)
                for _ in range(int(2 + 5 * k)):
                    x, y = self.edge[int(self.rng.integers(0, len(self.edge)))]
                    a = self.rng.uniform(0, 2 * np.pi)
                    L = self.rng.uniform(40, 110)
                    pts = lightning((x, y), (x + np.cos(a) * L, y + np.sin(a) * L), self.rng, 0.3, 4)
                    cv2.polylines(arcs, [pts], False, (255, 210, 130), 2, cv2.LINE_AA)
                    cv2.polylines(arcs, [pts], False, (255, 255, 255), 1, cv2.LINE_AA)
                out = cv2.add(out, arcs)
                out = cv2.add(out, glow(arcs, 3.0, 1.6))
        # Flash on departure.
        fl = float(smooth(self.GO - 0.04, self.GO, pe) * (1.0 - smooth(self.GO, self.GO + 0.12, pe)))
        if fl > 0.01:
            yy, xx = np.ogrid[0:H, 0:W]
            cy = top + (bottom - top) * 0.45
            f = np.exp(-(((xx - cx) ** 2) / (2 * (W * 0.18) ** 2) + ((yy - cy) ** 2) / (2 * (H * 0.25) ** 2))).astype(np.float32)
            out = blend(out, np.full_like(out, (255, 235, 210)), f * fl)
        # Trails.
        if self.mode == "out":
            ts = (pe - self.GO) * self.duration
            life = float(smooth(0.0, 0.1, ts))
            reveal = float(smooth(self.GO, self.GO + 0.1, pe))
        else:
            life = float(smooth(0.0, 0.12, p) * (1.0 - smooth(0.5, 0.75, p)))
            reveal = 1.0
        return self._trails(out, life, reveal)


# ====================================================================== burning photo
class BurnEffect(Effect):
    key = "burn"
    name = "Foto que se quema"
    pad_x = 0.25
    pad_top = 0.3

    def on_start(self, mask):
        h, w = mask.shape
        b = person_box(mask, 0.4)
        ph = (b[1] - b[0]) if b else h * 0.6
        dist = cv2.distanceTransform((mask > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
        dist /= max(1.0, float(dist.max()))
        n = noise(h, w, self.rng, scale=max(8, int(ph / 9)))
        field = (0.55 * dist + 0.45 * n).astype(np.float32)
        self.fs = cv2.resize(field, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
        self.brown = np.zeros((h, w, 3), np.uint8)
        self.brown[:] = (16, 30, 52)
        self.c1 = np.array([40, 140, 255], np.float32) * 1.3
        self.c2 = np.array([120, 230, 255], np.float32)
        self.pos = np.zeros((0, 2), np.float32)
        self.vel = np.zeros((0, 2), np.float32)
        self.age = np.zeros(0, np.float32)
        self.life = np.zeros(0, np.float32)

    def residue(self) -> bool:
        return len(self.age) > 0

    def _particles(self, out, dt, spawn):
        rng = self.rng
        if spawn is not None and len(spawn[0]):
            k = min(14, len(spawn[0]))
            idx = rng.choice(len(spawn[0]), k, replace=False)
            new = np.stack([spawn[1][idx], spawn[0][idx]], 1).astype(np.float32)
            self.pos = np.concatenate([self.pos, new])[-400:]
            v = np.stack([rng.normal(0, 25, k), -rng.uniform(50, 140, k)], 1).astype(np.float32)
            self.vel = np.concatenate([self.vel, v])[-400:]
            self.age = np.concatenate([self.age, np.zeros(k, np.float32)])[-400:]
            self.life = np.concatenate([self.life, rng.uniform(0.6, 1.4, k).astype(np.float32)])[-400:]
        if not len(self.age):
            return out
        self.age += dt
        self.vel[:, 0] += rng.normal(0, 40, len(self.age)) * dt
        self.pos += self.vel * dt
        alive = self.age < self.life
        self.pos, self.vel, self.age, self.life = self.pos[alive], self.vel[alive], self.age[alive], self.life[alive]
        layer = np.zeros_like(out)
        for (x, y), a, L in zip(self.pos, self.age, self.life):
            f = 1.0 - a / L
            cv2.circle(layer, (int(x), int(y)), 2, (int(60 * f), int(170 * f), int(255 * f)), -1, cv2.LINE_AA)
        out = cv2.add(out, layer)
        return cv2.add(out, glow(layer, 2.5, 1.2))

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return self._particles(bg.copy(), dt, None) if self.residue() else bg
        pe = p if self.mode == "out" else 1.0 - p
        f = -0.05 + 1.15 * float(smooth(0.04, 0.92, pe))
        h, w = mask.shape
        hs, ws = self.fs.shape
        # The whole fire front is computed at half resolution, then upscaled.
        ms = cv2.resize(mask, (ws, hs), interpolation=cv2.INTER_AREA)
        d = self.fs - np.float32(f)
        alpha = cv2.resize(ms * np.clip(d * np.float32(1 / 0.012), 0, 1), (w, h))
        char = np.clip(1.0 - (d - 0.02) * np.float32(10.0), 0, 1) * (d > 0)
        char = cv2.resize(char * np.float32(0.8), (w, h))
        person = blend(frame, self.brown, char)
        out = blend(bg, person, alpha)
        ember = (np.exp(-np.square(d * np.float32(1 / 0.018))) * ms).astype(np.float32)
        lay = ember[..., None] * self.c1 + (ember * ember * ember)[..., None] * self.c2
        lay8s = np.clip(lay, 0, 255).astype(np.uint8)
        lay8 = cv2.resize(cv2.add(lay8s, glow(lay8s, 2.0, 1.0)), (w, h))
        out = cv2.add(out, lay8)
        ember = cv2.resize(ember, (w, h), interpolation=cv2.INTER_NEAREST) if self.mode == "out" else ember
        spawn = np.nonzero(ember > 0.6) if self.mode == "out" else None
        return self._particles(out, dt, spawn)


# ====================================================================== cartoon
class CartoonEffect(Effect):
    key = "cartoon"
    name = "Huida de dibujos animados"

    roi_for = staticmethod(_full)

    def on_start(self, mask):
        H, W = mask.shape
        self.box = _box_or_default(mask)
        cx = self.box[4]
        self.dir = -1 if cx < W / 2 else 1  # leaves through the nearer side
        self.dust = None
        self.tex = noise(H, W, self.rng, scale=48, octaves=2)

    def _dust(self, mask):
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))
        m = cv2.dilate((mask > 0.4).astype(np.float32), k)
        m = cv2.GaussianBlur(m, (0, 0), 9)
        self.dust = np.clip(m * (0.55 + 0.45 * self.tex), 0, 1).astype(np.float32)

    def draw(self, frame, mask, bg, dt, p):
        H, W = mask.shape
        if self.mode is None:
            return bg
        pe = p if self.mode == "out" else 1.0 - p
        top, bottom, left, right, cx = self.box
        pw = right - left
        out = bg.copy()
        # Dust cloud shaped like you (only when leaving).
        if self.mode == "out" and pe >= 0.3:
            if self.dust is None:
                self._dust(mask)
            age = float(smooth(0.3, 1.0, pe))
            s = 1.0 + 0.15 * age
            M = np.float32([[s, 0, cx * (1 - s)], [0, s, bottom * (1 - s) - 20 * age]])
            d = cv2.warpAffine(self.dust, M, (W, H)) * 0.85 * (1.0 - age)
            col = np.clip(np.array([175, 195, 210], np.float32) * (0.8 + 0.3 * self.tex[..., None]), 0, 255).astype(np.uint8)
            out = blend(out, col, d)
        # Person: anticipation (squash), stretch and exit at full speed.
        a = float(smooth(0.0, 0.22, pe))
        st = float(smooth(0.24, 0.32, pe))
        go = float(smooth(0.3, 0.46, pe)) ** 2
        if go < 0.999:
            sx = (1 + 0.1 * a) * (1 + 0.9 * st)
            sy = (1 - 0.1 * a) * (1 - 0.12 * st)
            back = left if self.dir > 0 else right
            ax = cx if st < 0.01 else back
            tx = -self.dir * pw * 0.06 * a * (1 - st) + self.dir * W * 1.3 * go
            M = np.float32([[sx, 0, ax * (1 - sx) + tx], [0, sy, bottom * (1 - sy)]])
            pf = cv2.warpAffine(frame, M, (W, H))
            pm = cv2.warpAffine(mask, M, (W, H))
            kb = int(1 + 70 * float(smooth(0.28, 0.4, pe)))
            if kb > 2:
                pf = cv2.blur(pf, (kb, 1))
                pm = cv2.blur(pm, (kb, 1))
            out = blend(out, pf, pm)
        # Speed lines.
        sl = float(smooth(0.3, 0.36, pe) * (1.0 - smooth(0.45, 0.62, pe)))
        if sl > 0.01:
            lines = np.zeros_like(out)
            rng = np.random.default_rng(5)
            for _ in range(9):
                y = int(rng.uniform(top + 20, bottom - 10))
                L = int(rng.uniform(0.3, 0.7) * W)
                x0 = int(cx)
                cv2.line(lines, (x0, y), (x0 - self.dir * L, y), (255, 255, 255), int(rng.integers(2, 5)), cv2.LINE_AA)
            out = cv2.add(out, cv2.convertScaleAbs(lines, alpha=sl))
        if self.mode == "out":
            op = float(smooth(0.31, 0.36, pe) * (1.0 - smooth(0.62, 0.75, pe)))
            tx = int(np.clip(cx + self.dir * pw * 0.6, W * 0.15, W * 0.85))
            text(out, tr("ZOOM!"), int(H * 0.1), tx, int(top + (bottom - top) * 0.25), (40, 220, 255), op, italic=True,
                 stroke=5, stroke_color=(20, 20, 20))
        return out
