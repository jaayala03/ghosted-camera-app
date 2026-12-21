"""Renders docs/demo.gif for the README: the app's real effects on an illustrated character.

Usage (needs ffmpeg):  python scripts/make_demo_gif.py [output.gif]
"""
from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
app = QGuiApplication(sys.argv[:1])

from app import backgrounds, effects, i18n  # noqa: E402

i18n.set_language("en")
TW, TH = 1280, 720
FPS = 30  # effects are simulated at 30 fps; the GIF keeps one of every two frames
OUT_SIZE = (720, 405)
VIOLET, CYAN = QColor("#8b5cf6"), QColor("#22d3ee")

# (effect, live seconds, vanish seconds, empty seconds, return seconds)
SCENES = [("matrix", 1.3, 2.0, 0.4, 1.3), ("ufo", 0.7, 2.6, 0.4, 0.0), ("freeze", 0.7, 2.2, 0.5, 0.0)]


# ---------------------------------------------------------------------- character
SKIN, SKIN_D = QColor("#f1c19a"), QColor("#d99d74")
HAIR = QColor("#2a1f35")


def draw_character(t: float, talk: float, cx: float = 640, base: float = 720) -> np.ndarray:
    """Illustrated bust (original design) as premultiplied BGRA on a 1280x720 canvas."""
    img = QImage(TW, TH, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    bob = 5 * math.sin(t * 2.1)
    hy = 300 + bob  # head center
    # Body / hoodie
    body = QPainterPath()
    body.moveTo(cx - 330, base + 10)
    body.cubicTo(cx - 320, 520 + bob, cx - 190, 455 + bob, cx, 452 + bob)
    body.cubicTo(cx + 190, 455 + bob, cx + 320, 520 + bob, cx + 330, base + 10)
    body.closeSubpath()
    g = QLinearGradient(0, 450, 0, 720)
    g.setColorAt(0, QColor("#8b5cf6"))
    g.setColorAt(1, QColor("#4c1d95"))
    p.fillPath(body, g)
    # Hood collar
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#5b21b6"))
    p.drawEllipse(QRectF(cx - 120, 425 + bob, 240, 90))
    # Neck
    p.setBrush(SKIN_D)
    p.drawRoundedRect(QRectF(cx - 36, 370 + bob, 72, 100), 30, 30)
    # Drawstrings
    p.setPen(QPen(QColor("#ede9fe"), 7, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(cx - 40, 500 + bob), QPointF(cx - 46, 590 + bob))
    p.drawLine(QPointF(cx + 40, 500 + bob), QPointF(cx + 46, 590 + bob))
    # Hoodie logo (small ghost)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 220))
    gh = QPainterPath()
    gx, gy = cx + 140, 600 + bob
    gh.moveTo(gx - 22, gy + 26)
    gh.lineTo(gx - 22, gy)
    gh.arcTo(QRectF(gx - 22, gy - 22, 44, 44), 180, -180)
    gh.lineTo(gx + 22, gy + 26)
    for i in range(3):
        gh.lineTo(gx + 22 - 7.3 * (2 * i + 1), gy + 18)
        gh.lineTo(gx + 22 - 7.3 * (2 * i + 2), gy + 26)
    gh.closeSubpath()
    p.drawPath(gh)
    p.setBrush(QColor("#4c1d95"))
    p.drawEllipse(QPointF(gx - 8, gy), 4, 5)
    p.drawEllipse(QPointF(gx + 8, gy), 4, 5)
    # Ears
    p.setBrush(SKIN_D)
    p.drawEllipse(QPointF(cx - 92, hy + 10), 18, 26)
    p.drawEllipse(QPointF(cx + 92, hy + 10), 18, 26)
    # Head
    hg = QRadialGradient(cx - 25, hy - 30, 150)
    hg.setColorAt(0, QColor("#f8d2b0"))
    hg.setColorAt(1, SKIN)
    p.setBrush(hg)
    p.drawEllipse(QPointF(cx, hy), 92, 108)
    # Hair
    p.setBrush(HAIR)
    hair = QPainterPath()
    hair.moveTo(cx - 96, hy + 5)
    hair.cubicTo(cx - 110, hy - 120, cx + 30, hy - 160, cx + 98, hy - 60)
    hair.cubicTo(cx + 106, hy - 30, cx + 100, hy, cx + 94, hy + 8)
    hair.cubicTo(cx + 80, hy - 40, cx + 40, hy - 60, cx - 10, hy - 58)
    hair.cubicTo(cx - 40, hy - 40, cx - 70, hy - 50, cx - 80, hy - 20)
    hair.closeSubpath()
    p.drawPath(hair)
    # Brows
    lift = 4 * talk * abs(math.sin(t * 3))
    p.setPen(QPen(HAIR, 7, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(cx - 52, hy - 30 - lift), QPointF(cx - 20, hy - 34 - lift))
    p.drawLine(QPointF(cx + 20, hy - 34 - lift), QPointF(cx + 52, hy - 30 - lift))
    # Eyes (blink)
    ph = (t % 3.3)
    open_ = 0.12 if ph < 0.12 else 1.0
    p.setPen(Qt.NoPen)
    for ex in (cx - 36, cx + 36):
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QPointF(ex, hy + 2), 15, 17 * open_)
        if open_ > 0.5:
            p.setBrush(QColor("#2b2238"))
            p.drawEllipse(QPointF(ex + 2, hy + 4), 9, 10)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QPointF(ex + 5, hy), 3, 3)
    # Blush
    p.setBrush(QColor(244, 114, 182, 70))
    p.drawEllipse(QPointF(cx - 58, hy + 38), 16, 9)
    p.drawEllipse(QPointF(cx + 58, hy + 38), 16, 9)
    # Mouth
    my = hy + 55
    m = talk * (0.35 + 0.65 * abs(math.sin(t * 13.0) * math.sin(t * 7.3)))
    if m > 0.08:
        p.setBrush(QColor("#5a1a2b"))
        p.drawRoundedRect(QRectF(cx - 20, my - 4, 40, 6 + 22 * m), 12, 12)
        p.setBrush(QColor("#f47c8c"))
        p.drawEllipse(QPointF(cx, my + 2 + 18 * m), 11, 5 * m + 1)
    else:
        p.setPen(QPen(QColor("#7a2b3b"), 6, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(cx - 24, my - 18, 48, 30), 200 * 16, 140 * 16)
    # Headset
    p.setPen(QPen(QColor("#0e7490"), 14, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(cx - 108, hy - 128, 216, 230), 10 * 16, 160 * 16)
    p.setPen(QPen(CYAN, 8, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(cx - 108, hy - 128, 216, 230), 12 * 16, 156 * 16)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#0f172a"))
    p.drawRoundedRect(QRectF(cx - 124, hy - 22, 36, 66), 14, 14)
    p.drawRoundedRect(QRectF(cx + 88, hy - 22, 36, 66), 14, 14)
    p.setBrush(CYAN)
    p.drawRoundedRect(QRectF(cx - 118, hy - 12, 10, 46), 5, 5)
    p.drawRoundedRect(QRectF(cx + 108, hy - 12, 10, 46), 5, 5)
    p.setPen(QPen(QColor("#0f172a"), 6, Qt.SolidLine, Qt.RoundCap))
    mic = QPainterPath(QPointF(cx - 104, hy + 40))
    mic.quadTo(QPointF(cx - 95, hy + 78), QPointF(cx - 38, hy + 72))
    p.drawPath(mic)
    p.setPen(Qt.NoPen)
    p.setBrush(CYAN)
    p.drawEllipse(QPointF(cx - 34, hy + 72), 8, 8)
    p.end()
    a = np.frombuffer(img.constBits(), np.uint8).reshape(TH, TW, 4).copy()
    return a


def comp(bg: np.ndarray, char: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    a = char[..., 3:4].astype(np.float32) / 255.0
    frame = (bg.astype(np.float32) * (1 - a) + char[..., :3].astype(np.float32)).clip(0, 255).astype(np.uint8)
    mask = np.ascontiguousarray(a[..., 0])
    return frame, mask


# ---------------------------------------------------------------------- captions
def pill(frame: np.ndarray, text: str, y: float, px: int, accent: bool) -> np.ndarray:
    img = QImage(TW, TH, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    f = QFont("Segoe UI")
    f.setPixelSize(px)
    f.setBold(True)
    p.setFont(f)
    w = QFontMetricsF(f).horizontalAdvance(text) + px * 1.6
    r = QRectF((TW - w) / 2, y, w, px * 1.8)
    p.setPen(Qt.NoPen)
    if accent:
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, VIOLET)
        g.setColorAt(1, CYAN)
        p.setBrush(QBrush(g))
    else:
        p.setBrush(QColor(10, 11, 16, 205))
    p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
    p.setPen(QColor("white"))
    p.drawText(r, Qt.AlignCenter, text)
    p.end()
    return comp(frame, np.frombuffer(img.constBits(), np.uint8).reshape(TH, TW, 4))[0]


def frames():
    t, dt = 0.0, 1.0 / FPS
    for n, (key, live, out, gone, back) in enumerate(SCENES):
        bg = np.ascontiguousarray(backgrounds.preset(backgrounds.theme_for(key) or "studio", TW, TH)).copy()
        fx = effects.create(key)
        fx.rng = np.random.default_rng(5)
        name = effects.EFFECTS[key][0].split(" · ")[0]
        started = returning = False
        total = live + out + gone + back
        for i in range(round(total * FPS)):
            lt = i * dt
            t += dt
            frame, mask = comp(bg, draw_character(t, 1.0 if lt < live and n == 0 else 0.0))
            if lt < live:
                img = frame
            else:
                if not started:
                    fx.start("out", mask, out)
                    started = True
                if back and lt >= live + out + gone and not returning:
                    fx.start("in", mask, back)
                    returning = True
                img, _ = fx.render(frame, mask, bg, dt)
            if n == 0 and lt < live + 0.5:
                img = pill(img, "“See you!”", 26, 46, True)
            elif returning:
                img = pill(img, "“I'm back”", 26, 46, True)
            else:
                img = pill(img, name, 26, 36, False)
            if i % 2 == 0:
                yield cv2.resize(img, OUT_SIZE, interpolation=cv2.INTER_AREA)


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "demo.gif"
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OUT_SIZE[0]}x{OUT_SIZE[1]}",
         "-r", str(FPS // 2), "-i", "-", "-filter_complex",
         "split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
         "-loop", "0", str(out)],
        stdin=subprocess.PIPE,
    )
    for f in frames():
        ff.stdin.write(f.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    print(out, f"{out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
