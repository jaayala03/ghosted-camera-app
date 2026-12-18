"""Code-generated scenery for the video game, movie and prank effects."""
from __future__ import annotations

import cv2
import numpy as np


def _grid(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return xx / w, yy / h


def _lerp(c0, c1, t):
    c0, c1 = np.array(c0, np.float32), np.array(c1, np.float32)
    return c0 + (c1 - c0) * t[..., None]


def _noise(h, w, seed, scale=8, octaves=4):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    amp = tot = 0.0
    amp = 1.0
    for o in range(octaves):
        n = scale * 2**o
        g = rng.random((max(2, n * h // w), n)).astype(np.float32)
        acc += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    acc /= tot
    return (acc - acc.min()) / (np.ptp(acc) + 1e-6)


def _vig(img, k=0.5):
    h, w = img.shape[:2]
    x, y = _grid(w, h)
    d = np.sqrt(((x - 0.5) / 0.5) ** 2 + ((y - 0.5) / 0.5) ** 2)
    return img * (1 - k * np.clip(d - 0.35, 0, 1) ** 1.2)[..., None]


def _done(img, seed, grain=2.0):
    n = np.random.default_rng(seed).normal(0, grain, img.shape).astype(np.float32)
    return np.clip(img + n, 0, 255).astype(np.uint8)


def _glow(layer, sigma, gain):
    return layer + cv2.GaussianBlur(layer, (0, 0), sigma) * gain


# ---------------------------------------------------------------- video games
def arcade(w, h):
    """Ciudad de noche en pixel art."""
    px = 8
    sw, sh = w // px, h // px
    rng = np.random.default_rng(101)
    y = np.linspace(0, 1, sh, dtype=np.float32)[:, None].repeat(sw, 1)
    img = _lerp((60, 20, 40), (120, 50, 110), y**1.5)  # BGR: night blue → purple
    img = (np.floor(img / 12) * 12)  # color bands, like 16-bit
    for _ in range(sw * sh // 70):
        img[rng.integers(0, sh // 2), rng.integers(0, sw)] = (230, 230, 255)
    cv2.circle(img, (int(sw * 0.8), int(sh * 0.18)), max(3, sh // 10), (200, 235, 255), -1)
    x = 0
    while x < sw:  # buildings with lit windows
        bw = int(rng.integers(5, 13))
        bh = int(rng.uniform(0.25, 0.6) * sh)
        tone = rng.uniform(0.6, 1.0)
        img[sh - bh :, x : x + bw] = np.array([55, 30, 40]) * tone
        for wy in range(sh - bh + 2, sh - 2, 3):
            for wx in range(x + 1, min(sw, x + bw - 1), 2):
                if rng.random() < 0.35:
                    img[wy, wx] = (90, 210, 255) if rng.random() < 0.8 else (255, 220, 120)
        x += bw + int(rng.integers(0, 2))
    out = cv2.resize(img.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)
    return out


def storm(w, h):
    """Landscape with a purple storm wall (battle royale)."""
    x, y = _grid(w, h)
    img = _lerp((90, 140, 235), (60, 50, 110), np.clip(y * 1.3, 0, 1))  # orange sunset → purple
    wall = np.clip(1 - np.abs(x - 0.82) / 0.22, 0, 1) ** 1.5
    streak = _noise(h, w, 102, 40, 3)
    streak = cv2.resize(cv2.resize(streak, (w, 8)), (w, h))  # vertical streaks
    img = img * (1 - 0.7 * wall[..., None]) + (wall * (0.6 + 0.4 * streak))[..., None] * np.array([200, 60, 160], np.float32)
    edge = np.exp(-(((x - 0.62) / 0.012) ** 2)) * (y < 0.78)
    img += _glow(edge.astype(np.float32), 8, 1.5)[..., None] * np.array([255, 120, 220], np.float32) * 0.6
    hills = 0.72 + 0.05 * np.sin(x * 9) + 0.03 * np.sin(x * 23 + 1)
    img = np.where((y > hills)[..., None], np.array([40, 45, 35], np.float32) * (0.8 + 0.2 * _noise(h, w, 103)[..., None]), img)
    return _done(_vig(img, 0.45), 104)


def voxel(w, h):
    """Block landscape with grass and dirt."""
    b = 40
    gw, gh = w // b + 1, h // b + 1
    rng = np.random.default_rng(111)
    x, y = _grid(w, h)
    img = _lerp((250, 200, 130), (255, 225, 175), y)  # sky
    for _ in range(5):  # block clouds
        cx, cy = int(rng.integers(0, gw)), int(rng.integers(0, gh // 3))
        for dx in range(int(rng.integers(3, 6))):
            for dy in range(int(rng.integers(1, 3))):
                cv2.rectangle(img, ((cx + dx) * b, (cy + dy) * b), ((cx + dx + 1) * b, (cy + dy + 1) * b), (250, 250, 250), -1)
    hgt = int(gh * 0.62)
    tex = np.random.default_rng(112)
    for c in range(gw):
        hgt = int(np.clip(hgt + rng.integers(-1, 2), gh * 0.5, gh * 0.78))
        for r in range(hgt, gh):
            base = np.array([70, 175, 95] if r == hgt else ([60, 105, 145] if r < hgt + 3 else [120, 120, 125]), np.float32)
            blk = base * tex.uniform(0.85, 1.1, (b // 8, b // 8, 1))
            blk = cv2.resize(blk, (b, b), interpolation=cv2.INTER_NEAREST)
            y0, x0 = r * b, c * b
            hh, ww = img[y0 : y0 + b, x0 : x0 + b].shape[:2]
            img[y0 : y0 + b, x0 : x0 + b] = blk[:hh, :ww]
    return np.clip(img, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- movies
def night(w, h):
    """Night field with a big moon (abduction)."""
    x, y = _grid(w, h)
    img = _lerp((50, 18, 8), (90, 70, 30), np.clip(y * 1.25, 0, 1) ** 1.6)
    rng = np.random.default_rng(121)
    st = np.zeros((h, w), np.float32)
    n = w * h // 1200
    st[rng.integers(0, int(h * 0.7), n), rng.integers(0, w, n)] = rng.random(n) ** 2 * 255
    img += _glow(st, 1.5, 1.0)[..., None]
    moon = np.exp(-(((x - 0.22) * w / h) ** 2 + (y - 0.22) ** 2) / 0.012)
    img += _glow(moon.astype(np.float32), 25, 0.6)[..., None] * np.array([200, 225, 235], np.float32)
    for k, (lvl, tone) in enumerate([(0.72, 0.35), (0.8, 0.22), (0.9, 0.12)]):
        ridge = lvl + 0.04 * np.sin(x[0] * (4 + 3 * k) + k) + 0.02 * np.sin(x[0] * 13 + 2 * k)
        mask = y > ridge[None, :]
        img = np.where(mask[..., None], np.array([60, 70, 40], np.float32) * tone * 2, img)
    return _done(_vig(img, 0.4), 122)


def agency(w, h):
    """Dark, elegant corridor with light tubes (flash)."""
    x, y = _grid(w, h)
    img = _lerp((26, 24, 22), (14, 13, 12), y)
    slats = (np.sin(x * w / 14) > 0.6).astype(np.float32) * 6
    img += slats[..., None]
    lights = np.zeros((h, w), np.float32)
    for lx in (0.12, 0.3, 0.7, 0.88):
        cv2.rectangle(lights, (int(lx * w) - 3, int(h * 0.08)), (int(lx * w) + 3, int(h * 0.78)), 1.0, -1)
    lights = _glow(lights, 12, 2.2)
    img += lights[..., None] * np.array([235, 235, 225], np.float32) * 0.55
    floor = y > 0.8
    img = np.where(floor[..., None], img * 0.45 + np.flipud(img) * 0.25, img)
    return _done(_vig(img, 0.5), 132)


def jungle(w, h):
    """Dense jungle with light rays (camouflage)."""
    x, y = _grid(w, h)
    img = _lerp((120, 175, 150), (40, 80, 50), y)
    rng = np.random.default_rng(141)
    for layer, (n, dark, size) in enumerate([(160, 0.85, 0.06), (120, 0.6, 0.08), (80, 0.38, 0.11)]):
        canvas = np.zeros((h, w), np.float32)
        for _ in range(n):
            cx, cy = rng.uniform(0, w), rng.uniform(-0.1, 1.1) * h
            ax, ay = rng.uniform(0.4, 1.0) * size * w, rng.uniform(0.15, 0.3) * size * w
            cv2.ellipse(canvas, (int(cx), int(cy)), (int(ax), int(ay)), rng.uniform(0, 180), 0, 360, 1.0, -1, cv2.LINE_AA)
        canvas = cv2.GaussianBlur(canvas, (0, 0), 3 - layer)
        leaf = np.array([50, 130, 60], np.float32) * dark * (0.8 + 0.4 * _noise(h, w, 142 + layer, 16, 3))[..., None]
        img = img * (1 - canvas[..., None]) + leaf * canvas[..., None]
    rays = np.clip(np.sin((x * 1.0 + y * 0.6) * 26) * 0.5 + 0.5, 0, 1) ** 8 * np.clip(1 - y, 0, 1)
    img += cv2.GaussianBlur(rays.astype(np.float32), (0, 0), 6)[..., None] * np.array([120, 220, 200], np.float32) * 0.5
    return _done(_vig(img, 0.45), 143)


def road(w, h):
    """Night road to the horizon (fire trail)."""
    x, y = _grid(w, h)
    hz = 0.5
    img = _lerp((60, 25, 20), (110, 90, 210), np.clip(y / hz, 0, 1) ** 2)  # night → warm horizon
    rng = np.random.default_rng(151)
    st = np.zeros((h, w), np.float32)
    n = w * h // 2500
    st[rng.integers(0, int(h * 0.35), n), rng.integers(0, w, n)] = rng.random(n) * 200
    img += st[..., None]
    ground = y >= hz
    img[ground] = (30, 28, 26)
    t = np.clip((y - hz) / (1 - hz), 0, 1)
    road_half = 0.02 + 0.6 * t
    on_road = ground & (np.abs(x - 0.5) < road_half)
    img[on_road] = (45, 45, 48)
    dash = on_road & (np.abs(x - 0.5) < 0.004 + 0.012 * t) & (np.sin(1 / (t + 0.05) * 6) > 0)
    img[dash] = (60, 200, 240)
    lamps = np.zeros((h, w), np.float32)
    for k in range(1, 9):
        tt = (k / 9) ** 2
        yy = int((hz + tt * (1 - hz)) * h) - int(h * 0.25 * tt + 6)
        for side in (-1, 1):
            xx = int((0.5 + side * (0.04 + 0.75 * tt)) * w)
            cv2.circle(lamps, (xx, yy), max(2, int(10 * tt)), 1.0, -1, cv2.LINE_AA)
    img += _glow(lamps, 10, 2.0)[..., None] * np.array([90, 190, 255], np.float32) * 0.7
    return _done(_vig(img, 0.45), 152)


def hearth(w, h):
    """Dark room with the glow of a fire (burning photo)."""
    x, y = _grid(w, h)
    img = _lerp((20, 26, 38), (12, 16, 24), y)
    wood = _noise(h, w, 161, 3, 3)
    wood = cv2.resize(cv2.resize(wood, (w, 12)), (w, h))
    img *= (0.8 + 0.4 * wood)[..., None]
    fire = np.exp(-(((x - 0.5) / 0.45) ** 2 + ((y - 1.05) / 0.45) ** 2))
    img += fire[..., None] * np.array([30, 110, 255], np.float32) * 0.75
    rng = np.random.default_rng(162)
    emb = np.zeros((h, w), np.float32)
    for _ in range(60):
        cv2.circle(emb, (int(rng.uniform(0, w)), int(rng.uniform(0.3, 1.0) * h)), int(rng.uniform(1, 4)), rng.uniform(0.3, 1.0), -1, cv2.LINE_AA)
    img += _glow(emb, 4, 1.5)[..., None] * np.array([60, 170, 255], np.float32)
    return _done(_vig(img, 0.5), 163)


def glacier(w, h):
    """Blue glacier with ice peaks (frozen)."""
    x, y = _grid(w, h)
    img = _lerp((250, 225, 190), (255, 245, 230), y)
    rng = np.random.default_rng(171)
    for k, (base, tone) in enumerate([(0.55, (245, 215, 170)), (0.68, (235, 195, 140)), (0.82, (250, 240, 225))]):
        pts = [(0, h)]
        xx = 0.0
        while xx < 1.05:
            pts.append((int(xx * w), int((base - rng.uniform(0.05, 0.22)) * h)))
            xx += rng.uniform(0.04, 0.12)
            pts.append((int(xx * w), int((base + rng.uniform(-0.02, 0.04)) * h)))
            xx += rng.uniform(0.03, 0.08)
        pts.append((w, h))
        m = np.zeros((h, w), np.float32)
        cv2.fillPoly(m, [np.array(pts, np.int32)], 1.0, cv2.LINE_AA)
        shade = np.array(tone, np.float32) * (0.85 + 0.25 * _noise(h, w, 172 + k, 6, 3))[..., None]
        img = img * (1 - m[..., None]) + shade * m[..., None]
    snow = y > 0.92
    img[snow] = (250, 248, 245)
    return _done(_vig(img, 0.3), 173, 1.5)


def toon(w, h):
    """Cartoon landscape with outlines (escape)."""
    x, y = _grid(w, h)
    img = _lerp((250, 200, 110), (255, 230, 170), y)
    ink = (40, 40, 50)
    cv2.circle(img, (int(w * 0.85), int(h * 0.18)), int(h * 0.09) + 4, ink, -1, cv2.LINE_AA)
    cv2.circle(img, (int(w * 0.85), int(h * 0.18)), int(h * 0.09), (80, 220, 255), -1, cv2.LINE_AA)
    rng = np.random.default_rng(181)
    for cx, cy in ((0.18, 0.2), (0.5, 0.12), (0.66, 0.3)):
        blobs = [(int((cx + dx) * w), int((cy + dy) * h), int(r * h)) for dx, dy, r in
                 ((0, 0, 0.07), (0.05, -0.03, 0.08), (0.1, 0, 0.065), (0.05, 0.02, 0.07))]
        for bx, by, r in blobs:
            cv2.circle(img, (bx, by), r + 4, ink, -1, cv2.LINE_AA)
        for bx, by, r in blobs:
            cv2.circle(img, (bx, by), r, (255, 255, 255), -1, cv2.LINE_AA)
    for k, (cx, rx, ry, col) in enumerate([(0.2, 0.45, 0.3, (90, 200, 120)), (0.75, 0.5, 0.26, (70, 180, 100))]):
        c = (int(cx * w), int(h * 1.02))
        cv2.ellipse(img, c, (int(rx * w) + 5, int(ry * h) + 5), 0, 180, 360, ink, -1, cv2.LINE_AA)
        cv2.ellipse(img, c, (int(rx * w), int(ry * h)), 0, 180, 360, col, -1, cv2.LINE_AA)
    return np.clip(img, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- pranks
def retro_room(w, h):
    """80s living room with wood panels (VHS)."""
    x, y = _grid(w, h)
    plank = 90
    col = (np.arange(w) // plank) % 3
    tones = np.array([[38, 70, 110], [32, 60, 98], [44, 78, 120]], np.float32)
    img = tones[col][None, :, :].repeat(h, 0)
    grain = _noise(h, w, 191, 4, 3)
    grain = cv2.resize(cv2.resize(grain, (24, h)), (w, h))
    img *= (0.8 + 0.35 * grain)[..., None]
    gaps = (np.arange(w) % plank) < 3
    img[:, gaps] *= 0.45
    img[int(h * 0.88) :] = (25, 35, 48)
    lamp = np.exp(-(((x - 0.15) / 0.3) ** 2 + ((y - 0.3) / 0.5) ** 2))
    img += lamp[..., None] * np.array([40, 110, 170], np.float32) * 0.6
    return _done(_vig(img, 0.55), 192)


SCENES = {
    "arcade": arcade,
    "storm": storm,
    "voxel": voxel,
    "night": night,
    "agency": agency,
    "jungle": jungle,
    "road": road,
    "hearth": hearth,
    "glacier": glacier,
    "toon": toon,
    "retro": retro_room,
}
