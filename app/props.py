"""Objects that take your place when you vanish (drawn with QPainter → BGRA)."""
from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontDatabase, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF

from .i18n import register, tr

register({
    "MILK": "LECHE",
    "WHOLE · 1 LITER": "ENTERA · 1 LITRO",
    "MISSING": "SE BUSCA",
    "Have you seen me?": "¿Lo has visto?",
    "Last seen in this call": "Visto por última vez en esta llamada",
    "Be right": "Vuelvo",
    "back": "enseguida",
})


def _to_bgra(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = img.width(), img.height()
    arr = np.frombuffer(img.constBits(), np.uint8, img.bytesPerLine() * h).reshape(h, img.bytesPerLine() // 4, 4)
    return arr[:, :w].copy()  # ARGB32 in little-endian = BGRA


def _from_bgr(bgr: np.ndarray) -> QImage:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888).copy()


def _poly(*pts) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _font(family: str, px: int, bold: bool = True) -> QFont:
    f = QFont(family)
    f.setPixelSize(px)
    f.setBold(bold)
    return f


def milk_carton(face_bgr: np.ndarray | None) -> np.ndarray:
    W, H = 380, 600
    img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    p.setPen(QPen(QColor(150, 160, 175), 2))
    # Side (darker) and front.
    p.setBrush(QColor(206, 214, 228))
    p.drawPolygon(_poly((290, 160), (345, 140), (345, 570), (290, 592)))
    p.setBrush(QColor(84, 140, 210))
    p.drawPolygon(_poly((290, 160), (345, 140), (345, 230), (290, 255)))
    g = QLinearGradient(40, 0, 290, 0)
    g.setColorAt(0, QColor(246, 248, 252))
    g.setColorAt(1, QColor(232, 237, 245))
    p.setBrush(QBrush(g))
    p.drawRect(QRectF(40, 160, 250, 432))
    # Gable top and top flap.
    p.setBrush(QColor(236, 240, 247))
    p.drawPolygon(_poly((40, 160), (290, 160), (270, 52), (60, 52)))
    p.setBrush(QColor(214, 222, 236))
    p.drawPolygon(_poly((290, 160), (345, 140), (322, 46), (270, 52)))
    p.setBrush(QColor(242, 245, 250))
    p.drawRect(QRectF(60, 22, 210, 30))
    p.setBrush(QColor(52, 120, 220))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(88, 74, 58, 58))  # blue cap
    # Blue band with MILK.
    p.setBrush(QColor(52, 120, 220))
    p.drawRect(QRectF(40, 170, 250, 92))
    p.setPen(QColor(255, 255, 255))
    p.setFont(_font("Arial Black", 58))
    p.drawText(QRectF(40, 168, 250, 72), int(Qt.AlignmentFlag.AlignCenter), tr("MILK"))
    p.setFont(_font("Segoe UI", 17))
    p.drawText(QRectF(40, 232, 250, 26), int(Qt.AlignmentFlag.AlignCenter), tr("WHOLE · 1 LITER"))
    # MISSING sign.
    p.setPen(QColor(205, 30, 40))
    p.setFont(_font("Arial Black", 40))
    p.drawText(QRectF(40, 272, 250, 52), int(Qt.AlignmentFlag.AlignCenter), tr("MISSING"))
    photo = QRectF(85, 330, 160, 170)
    p.setPen(QPen(QColor(40, 40, 40), 3))
    p.setBrush(QColor(200, 200, 200))
    p.drawRect(photo)
    if face_bgr is not None and face_bgr.size:
        # "Newspaper" photo: gray, some contrast.
        gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        sep = cv2.merge([gray, gray, gray])
        p.drawImage(photo.adjusted(3, 3, -3, -3), _from_bgr(sep))
    p.setPen(QColor(40, 40, 40))
    p.setFont(_font("Segoe UI", 20))
    p.drawText(QRectF(40, 504, 250, 32), int(Qt.AlignmentFlag.AlignCenter), tr("Have you seen me?"))
    p.setFont(_font("Segoe UI", 14, bold=False))
    p.drawText(QRectF(40, 536, 250, 26), int(Qt.AlignmentFlag.AlignCenter), tr("Last seen in this call"))
    p.end()
    return _to_bgra(img)


def paper_bag() -> np.ndarray:
    W, H = 420, 520
    img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    rng = np.random.default_rng(5)
    kraft = QColor(196, 152, 104)
    # Crumpled top edge.
    top = [(30 + i * 30, 70 + rng.normal(0, 9)) for i in range(13)]
    body = QPainterPath()
    body.moveTo(*top[0])
    for x, y in top[1:]:
        body.lineTo(x, y)
    body.lineTo(400, 512)
    body.lineTo(20, 512)
    body.closeSubpath()
    g = QLinearGradient(0, 0, W, 0)
    g.setColorAt(0.0, kraft.darker(118))
    g.setColorAt(0.12, kraft)
    g.setColorAt(0.85, kraft.lighter(104))
    g.setColorAt(1.0, kraft.darker(125))
    p.setPen(QPen(kraft.darker(140), 2))
    p.setBrush(QBrush(g))
    p.drawPath(body)
    # Inside visible through the opening.
    inner = QPainterPath()
    inner.moveTo(*top[0])
    for x, y in top[1:]:
        inner.lineTo(x, y)
    for x, y in reversed(top):
        inner.lineTo(x, y + 18 + rng.normal(0, 4))
    p.setBrush(kraft.darker(160))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(inner)
    # Side folds.
    p.setPen(QPen(kraft.darker(135), 2))
    p.drawLine(QPointF(62, 100), QPointF(52, 505))
    p.drawLine(QPointF(358, 100), QPointF(368, 505))
    p.setPen(QPen(kraft.darker(120), 1))
    p.drawLine(QPointF(40, 440), QPointF(380, 440))
    # Marker-written message.
    p.save()
    p.translate(210, 280)
    p.rotate(-6)
    p.setPen(QColor(45, 30, 20))
    fams = set(QFontDatabase.families())
    fam = next((f for f in ("Ink Free", "Segoe Print", "Comic Sans MS") if f in fams), "Segoe UI")
    p.setFont(_font(fam, 54))
    p.drawText(QRectF(-180, -90, 360, 90), int(Qt.AlignmentFlag.AlignCenter), tr("Be right"))
    p.drawText(QRectF(-180, -10, 360, 90), int(Qt.AlignmentFlag.AlignCenter), tr("back"))
    p.restore()
    p.end()
    out = _to_bgra(img)
    # Paper texture.
    noise = rng.normal(0, 7, out.shape[:2]).astype(np.float32)
    a = out[..., 3] > 0
    for c in range(3):
        ch = out[..., c].astype(np.float32)
        ch[a] += noise[a]
        out[..., c] = np.clip(ch, 0, 255).astype(np.uint8)
    return out


def make(key: str, face_bgr: np.ndarray | None = None) -> np.ndarray | None:
    if key == "milk":
        return milk_carton(face_bgr)
    if key == "bag":
        return paper_bag()
    return None


class PropLayer:
    """Object already scaled and positioned, with its contact shadow, ready to composite fast."""

    def __init__(self, prop: np.ndarray, frame_shape: tuple[int, ...], cx: float, bottom: float, height: float) -> None:
        self._args = (prop, frame_shape, cx, bottom, height)
        self._scaled: dict[float, PropLayer] = {}
        H, W = frame_shape[:2]
        ph, pw = prop.shape[:2]
        s = height / ph
        nw, nh = max(2, int(pw * s)), max(2, int(ph * s))
        pr = cv2.resize(prop, (nw, nh), interpolation=cv2.INTER_AREA)
        # Region it covers (object + shadow), clipped to the frame.
        sx = int(nw * 0.75)
        x0, x1 = int(cx - max(nw / 2, sx)), int(cx + max(nw / 2, sx))
        y0, y1 = int(bottom - nh), int(bottom + nh * 0.08)
        self.box = (max(0, y0), min(H, y1), max(0, x0), min(W, x1))
        ya, yb, xa, xb = self.box
        self.ok = xa < xb and ya < yb
        if not self.ok:
            return
        rh, rw = yb - ya, xb - xa
        # Shadow (darkens) and object, in region coordinates.
        sh = np.zeros((rh, rw), np.float32)
        cv2.ellipse(sh, (int(cx - xa), int(bottom - ya)), (int(nw * 0.62), max(2, int(nh * 0.05))), 0, 0, 360, 1.0, -1)
        self.shadow = cv2.GaussianBlur(sh, (0, 0), max(2.0, nh * 0.025)) * 0.45
        self.rgb = np.zeros((rh, rw, 3), np.uint8)
        self.a = np.zeros((rh, rw), np.float32)
        px0, py0 = int(cx - nw / 2) - xa, int(bottom - nh) - ya
        qa, qb = max(0, py0), min(rh, py0 + nh)
        ra, rb = max(0, px0), min(rw, px0 + nw)
        if qa < qb and ra < rb:
            crop = pr[qa - py0 : qb - py0, ra - px0 : rb - px0]
            self.rgb[qa:qb, ra:rb] = crop[..., :3]
            self.a[qa:qb, ra:rb] = crop[..., 3].astype(np.float32) / 255.0

    def apply(self, img: np.ndarray, alpha: float, scale: float = 1.0) -> np.ndarray:
        if alpha <= 0.01 or scale <= 0.02:
            return img
        if abs(scale - 1.0) > 0.01:  # "pop" animation: scaled version (cached)
            k = round(scale, 2)
            if k not in self._scaled:
                prop, shape, cx, bottom, height = self._args
                self._scaled[k] = PropLayer(prop, shape, cx, bottom, height * k)
            return self._scaled[k].apply(img, alpha)
        if not self.ok:
            return img
        ya, yb, xa, xb = self.box
        out = img.copy()
        reg = out[ya:yb, xa:xb]
        sh = self.shadow * alpha
        reg = cv2.blendLinear(reg, np.zeros_like(reg), cv2.subtract(1.0, sh), sh)
        a = self.a * alpha
        out[ya:yb, xa:xb] = cv2.blendLinear(reg, self.rgb, cv2.subtract(1.0, a), a)
        return out
