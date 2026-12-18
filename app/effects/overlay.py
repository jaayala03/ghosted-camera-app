"""Drawing helpers for the effects: text (with QPainter), boxes, spinner, noise and shards."""
from __future__ import annotations

from functools import lru_cache

import cv2
import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter


# ---------------------------------------------------------------- text
@lru_cache(maxsize=96)
def text_mask(text: str, px: int, family: str = "Segoe UI", bold: bool = True, pixel: int = 1, italic: bool = False) -> np.ndarray:
    """Alpha mask (float32 0..1) of the text. pixel>1 → 8-bit style (no antialiasing, upscaled)."""
    f = QFont(family)
    f.setPixelSize(max(6, px // pixel))
    f.setBold(bold)
    f.setItalic(italic)
    if pixel > 1:
        f.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
    fm = QFontMetrics(f)
    w, h = fm.horizontalAdvance(text) + 6, fm.height() + 4
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setFont(f)
    p.setPen(QColor(255, 255, 255))
    p.drawText(QPointF(3, fm.ascent() + 2), text)
    p.end()
    a = np.array(img.constBits(), np.uint8).reshape(h, img.bytesPerLine() // 4, 4)[:, :w, 3].astype(np.float32) / 255.0
    if pixel > 1:
        a = cv2.resize(a, (w * pixel, h * pixel), interpolation=cv2.INTER_NEAREST)
    a.setflags(write=False)
    return a


@lru_cache(maxsize=32)
def outline(mask_key: tuple, width: int) -> np.ndarray:
    a = text_mask(*mask_key)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * width + 1, 2 * width + 1))
    pad = cv2.copyMakeBorder(a, width, width, width, width, cv2.BORDER_CONSTANT, value=0)
    o = cv2.dilate(pad, k)
    o.setflags(write=False)
    return o


def paste(img: np.ndarray, a: np.ndarray, x: int, y: int, color, opacity: float = 1.0) -> np.ndarray:
    """Paints `color` with mask `a` at (x, y), top-left corner. Modifies img."""
    if opacity <= 0.003:
        return img
    h, w = a.shape
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return img
    al = a[y0 - y : y1 - y, x0 - x : x1 - x, None] * opacity
    roi = img[y0:y1, x0:x1].astype(np.float32)
    img[y0:y1, x0:x1] = (roi + (np.array(color, np.float32) - roi) * al).astype(np.uint8)
    return img


def paste_img(img: np.ndarray, src: np.ndarray, a: np.ndarray, x: int, y: int, opacity: float = 1.0) -> np.ndarray:
    """Pastes a BGR image with its alpha (float 0..1) at (x, y). Modifies img."""
    if opacity <= 0.003:
        return img
    h, w = a.shape
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return img
    al = a[y0 - y : y1 - y, x0 - x : x1 - x, None] * opacity
    roi = img[y0:y1, x0:x1].astype(np.float32)
    s = src[y0 - y : y1 - y, x0 - x : x1 - x].astype(np.float32)
    img[y0:y1, x0:x1] = (roi + (s - roi) * al).astype(np.uint8)
    return img


def text(img, s: str, px: int, cx: int, cy: int, color=(255, 255, 255), opacity=1.0, *, family="Segoe UI",
         bold=True, pixel=1, italic=False, shadow: int = 0, stroke: int = 0, stroke_color=(0, 0, 0), align="center"):
    """Text centered (or left-aligned with align='left') at (cx, cy). Modifies img."""
    key = (s, int(px), family, bold, int(pixel), italic)
    a = text_mask(*key)
    h, w = a.shape
    x = cx - w // 2 if align == "center" else cx
    y = cy - h // 2
    if stroke:
        o = outline(key, stroke)
        paste(img, o, x - stroke, y - stroke, stroke_color, opacity)
    if shadow:
        paste(img, a, x + shadow, y + shadow, (0, 0, 0), opacity * 0.7)
    paste(img, a, x, y, color, opacity)
    return w, h


def box(img, x0, y0, x1, y1, color, opacity, radius=10):
    """Caja redondeada semitransparente. Modifica img."""
    H, W = img.shape[:2]
    x0, y0, x1, y1 = int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))
    if x1 <= x0 or y1 <= y0 or opacity <= 0:
        return img
    m = np.zeros((y1 - y0, x1 - x0), np.float32)
    r = int(min(radius, (x1 - x0) // 2, (y1 - y0) // 2))
    cv2.rectangle(m, (r, 0), (x1 - x0 - 1 - r, y1 - y0 - 1), 1.0, -1)
    cv2.rectangle(m, (0, r), (x1 - x0 - 1, y1 - y0 - 1 - r), 1.0, -1)
    for cx, cy in ((r, r), (x1 - x0 - 1 - r, r), (r, y1 - y0 - 1 - r), (x1 - x0 - 1 - r, y1 - y0 - 1 - r)):
        cv2.circle(m, (cx, cy), r, 1.0, -1, cv2.LINE_AA)
    return paste(img, m, x0, y0, color, opacity)


def spinner(img, cx: int, cy: int, r: int, t: float, color=(255, 255, 255), opacity=1.0, thick: int = 4):
    """Spinning loading circle."""
    if opacity <= 0.01:
        return img
    m = np.zeros((2 * r + 8, 2 * r + 8), np.float32)
    c = (r + 4, r + 4)
    cv2.circle(m, c, r, 0.25, thick, cv2.LINE_AA)
    a0 = (t * 400) % 360
    span = 60 + 200 * (0.5 + 0.5 * np.sin(t * 3.0))
    cv2.ellipse(m, c, (r, r), a0, 0, span, 1.0, thick, cv2.LINE_AA)
    return paste(img, m, cx - r - 4, cy - r - 4, color, opacity)


# ---------------------------------------------------------------- image
def noise(h: int, w: int, rng, scale: int = 16, octaves: int = 3) -> np.ndarray:
    """Ruido suave 0..1 (float32)."""
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(2, scale // (2**o))
        g = rng.random((max(2, h // s + 2), max(2, w // s + 2))).astype(np.float32)
        acc += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    acc /= tot
    lo, hi = float(acc.min()), float(acc.max())
    return (acc - lo) / (hi - lo + 1e-6)


def pixelate(img: np.ndarray, block: int) -> np.ndarray:
    if block <= 1:
        return img
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(1, w // block), max(1, h // block)), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)


def composite(frame: np.ndarray, mask: np.ndarray, bg: np.ndarray) -> np.ndarray:
    """The image as seen live (person over the background)."""
    m = mask.astype(np.float32)
    return cv2.blendLinear(bg, frame, cv2.subtract(1.0, m), m)


def lightning(p0, p1, rng, jag: float = 0.25, depth: int = 5) -> np.ndarray:
    """Jagged polyline between two points (midpoint displacement)."""
    pts = [np.array(p0, np.float32), np.array(p1, np.float32)]
    amp = jag * float(np.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    for _ in range(depth):
        new = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            mid = (a + b) / 2
            d = b - a
            n = np.array([-d[1], d[0]], np.float32)
            n /= float(np.hypot(*n)) + 1e-6
            new += [mid + n * rng.normal(0, amp), b]
        pts = new
        amp *= 0.5
    return np.array(pts, np.int32)


# ---------------------------------------------------------------- shards
class Shards:
    """Pieces (triangles or squares) of an image that fly, spin and fade.

    Built once; render() draws each piece with a small affine transform.
    """

    def __init__(self, img: np.ndarray, mask: np.ndarray, rng, cell: int, tri: bool = True, max_pieces: int = 240):
        h, w = mask.shape
        area = float((mask > 0.4).sum())
        cell = int(max(cell, np.sqrt(area / max_pieces) * (1.0 if not tri else 1.35)))
        self.cell = cell
        gh, gw = h // cell + 2, w // cell + 2
        vx = (np.arange(gw) * cell).astype(np.float32)[None, :].repeat(gh, 0)
        vy = (np.arange(gh) * cell).astype(np.float32)[:, None].repeat(gw, 1)
        if tri:  # shuffled vertices: irregular pieces
            vx += rng.uniform(-0.35, 0.35, vx.shape).astype(np.float32) * cell
            vy += rng.uniform(-0.35, 0.35, vy.shape).astype(np.float32) * cell
        self.pieces = []
        # Silhouette coverage per cell: empty cells (most of them) are skipped.
        mh, mw = (gh - 1) * cell, (gw - 1) * cell
        mpad = np.zeros((mh, mw), np.float32)
        mpad[: min(h, mh), : min(w, mw)] = mask[: min(h, mh), : min(w, mw)]
        cov = cv2.resize(mpad, (gw - 1, gh - 1), interpolation=cv2.INTER_AREA)
        cov = cv2.dilate(cov, np.ones((3, 3), np.uint8))
        for r in range(gh - 1):
            for c in range(gw - 1):
                if cov[r, c] < 0.04:
                    continue
                quad = [(vx[r, c], vy[r, c]), (vx[r, c + 1], vy[r, c + 1]), (vx[r + 1, c + 1], vy[r + 1, c + 1]), (vx[r + 1, c], vy[r + 1, c])]
                polys = [quad] if not tri else (
                    [[quad[0], quad[1], quad[2]], [quad[0], quad[2], quad[3]]] if rng.random() < 0.5
                    else [[quad[0], quad[1], quad[3]], [quad[1], quad[2], quad[3]]]
                )
                for poly in polys:
                    pts = np.array(poly, np.float32)
                    x0, y0 = np.floor(pts.min(0)).astype(int)
                    x1, y1 = np.ceil(pts.max(0)).astype(int) + 1
                    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
                    if x1 - x0 < 2 or y1 - y0 < 2:
                        continue
                    pm = np.zeros((y1 - y0, x1 - x0), np.float32)
                    cv2.fillConvexPoly(pm, np.round(pts - (x0, y0)).astype(np.int32), 1.0, cv2.LINE_AA)
                    pm *= mask[y0:y1, x0:x1]
                    if pm.mean() < 0.12:
                        continue
                    # Square canvas so it can rotate without clipping.
                    s = int(np.ceil(np.hypot(x1 - x0, y1 - y0))) + 2
                    ox, oy = (s - (x1 - x0)) // 2, (s - (y1 - y0)) // 2
                    pa = np.zeros((s, s), np.float32)
                    pa[oy : oy + y1 - y0, ox : ox + x1 - x0] = pm
                    pc = np.zeros((s, s, 3), np.uint8)
                    pc[oy : oy + y1 - y0, ox : ox + x1 - x0] = img[y0:y1, x0:x1]
                    self.pieces.append((pc, pa, (x0 - ox + s / 2, y0 - oy + s / 2), s))
        n = len(self.pieces)
        self.n = n
        self.center = np.array([p[2] for p in self.pieces], np.float32).reshape(-1, 2)
        self.vel = np.zeros((n, 2), np.float32)
        self.spin = np.zeros(n, np.float32)
        self.delay = np.zeros(n, np.float32)
        self.life = np.ones(n, np.float32)

    def tint(self, fn) -> None:
        self.pieces = [(fn(pc), pa, c, s) for pc, pa, c, s in self.pieces]

    def render(self, out: np.ndarray, t: float, gravity: float = 0.0, fade_from: float = 0.6, shrink: float = 0.0) -> np.ndarray:
        """Draws the pieces on `out` (modifying it) at time t (seconds since the break)."""
        H, W = out.shape[:2]
        for i, (pc, pa, c, s) in enumerate(self.pieces):
            ti = t - float(self.delay[i])
            if ti < 0:
                ti = 0.0
            life = float(self.life[i])
            k = ti / life if life > 0 else 1.0
            alpha = 1.0 - float(np.clip((k - fade_from) / (1.0 - fade_from + 1e-6), 0, 1))
            if alpha <= 0.02:
                continue
            x = c[0] + self.vel[i, 0] * ti
            y = c[1] + self.vel[i, 1] * ti + 0.5 * gravity * ti * ti
            if y - s > H or x + s < 0 or x - s > W:
                continue
            ang = float(self.spin[i] * ti)
            sc = max(0.05, 1.0 - shrink * min(1.0, k))
            if abs(ang) > 0.5 or sc < 0.999:
                M = cv2.getRotationMatrix2D((s / 2, s / 2), ang, sc)
                pci = cv2.warpAffine(pc, M, (s, s), flags=cv2.INTER_LINEAR)
                pai = cv2.warpAffine(pa, M, (s, s), flags=cv2.INTER_LINEAR)
            else:
                pci, pai = pc, pa
            x0, y0 = int(round(x - s / 2)), int(round(y - s / 2))
            X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(W, x0 + s), min(H, y0 + s)
            if X0 >= X1 or Y0 >= Y1:
                continue
            a = pai[Y0 - y0 : Y1 - y0, X0 - x0 : X1 - x0, None] * alpha
            roi = out[Y0:Y1, X0:X1].astype(np.float32)
            out[Y0:Y1, X0:X1] = (roi + (pci[Y0 - y0 : Y1 - y0, X0 - x0 : X1 - x0] - roi) * a).astype(np.uint8)
        return out
