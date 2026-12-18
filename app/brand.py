"""Identity: name, credits and logo (drawn with QPainter, no external files)."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap, QRadialGradient

APP_NAME = "Ghosted"
VERSION = "1.0.0"
TAGLINE = "Vanish from your video calls"  # translated with i18n in the UI
AUTHOR = "jaayala03dev"
AUTHOR_GITHUB = "https://github.com/jaayala03"
AUTHOR_WEB = "https://jonathanayala.com.co"
REPO_URL = "https://github.com/jaayala03/ghosted-camera-app"
ISSUES_URL = REPO_URL + "/issues"
LICENSE = "MIT"
VIOLET = "#8b5cf6"
CYAN = "#22d3ee"


def _silhouette(s: float) -> QPainterPath:
    """Busto: cabeza + hombros."""
    p = QPainterPath()
    p.addEllipse(QPointF(s * 0.44, s * 0.38), s * 0.15, s * 0.16)
    body = QPainterPath()
    body.addEllipse(QPointF(s * 0.44, s * 0.97), s * 0.31, s * 0.31)
    return p.united(body)


def logo_pixmap(size: int = 256, rounded: bool = True) -> QPixmap:
    s = float(size)
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Background: squircle with a violet → cyan gradient and a soft glow.
    tile = QPainterPath()
    if rounded:
        tile.addRoundedRect(QRectF(0, 0, s, s), s * 0.25, s * 0.25)
    else:
        tile.addRect(QRectF(0, 0, s, s))
    g = QLinearGradient(0, 0, s, s)
    g.setColorAt(0.0, QColor("#6d28d9"))
    g.setColorAt(0.55, QColor(VIOLET))
    g.setColorAt(1.0, QColor(CYAN))
    p.fillPath(tile, QBrush(g))
    shine = QRadialGradient(QPointF(s * 0.3, s * 0.2), s * 0.7)
    shine.setColorAt(0.0, QColor(255, 255, 255, 60))
    shine.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(tile, QBrush(shine))
    p.setClipPath(tile)

    # Silhouette cut in steps that dissolves into pixels toward the top right.
    sil = _silhouette(s)
    cell = s / 18
    rng = random.Random(7)
    keep = QPainterPath()
    cuts = []
    rows = int(s / cell) + 1
    for r in range(rows):
        y = r * cell
        cut = s * 0.53 + s * 0.02 * math.sin(r * 0.7) + cell * rng.choice((0, 0, 0, 1))
        cut = round(cut / cell) * cell
        cuts.append(cut)
        keep.addRect(QRectF(0, y, cut, cell))
    p.save()
    p.setClipPath(keep, Qt.ClipOperation.IntersectClip)
    p.fillPath(sil, QColor(255, 255, 255))
    p.restore()

    for r in range(rows):
        y = r * cell
        x = cuts[r]
        while x < s:
            c = QPointF(x + cell / 2, y + cell / 2)
            if sil.contains(c) and rng.random() < 0.75:
                d = (x - cuts[r]) / (s * 0.5)  # 0 at the cut → 1 far away
                k = min(1.0, d * 1.6 + rng.random() * 0.25)
                dx, dy = s * 0.14 * k + rng.uniform(0, cell), -s * 0.16 * k * rng.uniform(0.6, 1.2)
                sz = cell * (0.85 - 0.45 * k)
                a = int(255 * (1.0 - 0.8 * k))
                col = QColor(255, 255, 255, a) if rng.random() < 0.7 else QColor(200, 250, 255, a)
                p.fillRect(QRectF(c.x() + dx - sz / 2, c.y() + dy - sz / 2, sz, sz), col)
            x += cell
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(logo_pixmap(sz))
    return icon
