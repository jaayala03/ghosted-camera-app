"""Empty background ("clean plate") and how it blends with the live image.

- BackgroundModel works in sensor coordinates (the full webcam image),
  so it stays valid while auto framing moves the "camera".
- If the user captures the background, it is frozen (only exposure is corrected).
- Harmonizer matches, every frame, the color/light of the saved background to the live
  image around the person and adds the same noise the camera has.
"""
from __future__ import annotations

import json

import cv2
import numpy as np

from .config import BACKGROUND_PATH

META_PATH = BACKGROUND_PATH.with_suffix(".json")
ANALYSIS = (160, 90)


class BackgroundModel:
    def __init__(self) -> None:
        self.plate: np.ndarray | None = None  # float32 HxWx3 (sensor)
        self.seen: np.ndarray | None = None  # uint8 HxW, 255 = observed background pixel
        self.captured = False
        self.version = 0  # changes when the plate changes (for caches)
        self._filled: np.ndarray | None = None
        self._tick = 0
        self._gain = np.ones(3, np.float32)
        self._ref_small: np.ndarray | None = None
        self._kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))

    def _ensure(self, frame: np.ndarray) -> None:
        if self.plate is None or self.plate.shape != frame.shape:
            self.plate = frame.astype(np.float32)
            self.seen = np.zeros(frame.shape[:2], np.uint8)
            self.captured = False
            self._invalidate()

    def _invalidate(self) -> None:
        self._filled = None
        self.version += 1

    # ------------------------------------------------------------------ learning
    def update(self, frame: np.ndarray, mask: np.ndarray) -> None:
        """frame in sensor space; mask (any proportional size) 1 = person."""
        self._ensure(frame)
        self._tick += 1
        if self.captured:
            if self._tick % 10 == 0:
                self._update_gain(frame, mask)
            return
        if self._tick % 2:  # learning every 2 frames is enough
            return
        h, w = frame.shape[:2]
        small = cv2.resize((mask > 0.03).astype(np.uint8), (w // 4, h // 4), interpolation=cv2.INTER_NEAREST)
        small = cv2.dilate(small, self._kernel)
        bg = cv2.resize(1 - small, (w, h), interpolation=cv2.INTER_NEAREST)
        new = cv2.bitwise_and(bg, (self.seen == 0).astype(np.uint8))
        if new.any():
            sel = new.astype(bool)
            self.plate[sel] = frame[sel]
        cv2.accumulateWeighted(frame, self.plate, 0.03, mask=bg)
        self.seen[bg.astype(bool)] = 255
        if self._tick % 10 == 0:
            self._invalidate()

    def _update_gain(self, frame: np.ndarray, mask: np.ndarray) -> None:
        f = cv2.resize(frame, ANALYSIS, interpolation=cv2.INTER_AREA).astype(np.float32)
        m = cv2.resize(mask, ANALYSIS, interpolation=cv2.INTER_AREA)
        p = self._ref_small
        sel = m < 0.02
        diff = np.abs(f - p * self._gain).max(axis=2)
        sel &= diff < 40
        if sel.sum() < 200:
            return
        g = (f[sel].mean(axis=0) + 1) / (p[sel].mean(axis=0) + 1)
        self._gain = (0.8 * self._gain + 0.2 * np.clip(g, 0.6, 1.6)).astype(np.float32)
        self._invalidate()

    # ------------------------------------------------------------------ capture
    def capture(self, frames: list[np.ndarray]) -> None:
        self._ensure(frames[0])
        self.plate = np.median(np.stack(frames), axis=0).astype(np.float32)
        self._set_captured()

    def _set_captured(self) -> None:
        self.seen[:] = 255
        self.captured = True
        self._gain[:] = 1.0
        self._ref_small = cv2.resize(self.plate, ANALYSIS, interpolation=cv2.INTER_AREA)
        self._invalidate()

    def save(self, camera_name: str) -> None:
        if self.captured:
            cv2.imwrite(str(BACKGROUND_PATH), np.clip(self.plate, 0, 255).astype(np.uint8))
            META_PATH.write_text(json.dumps({"camera": camera_name}), encoding="utf-8")

    def load(self, camera_name: str, shape: tuple[int, ...]) -> bool:
        try:
            meta = json.loads(META_PATH.read_text(encoding="utf-8"))
            img = cv2.imread(str(BACKGROUND_PATH))
        except Exception:  # noqa: BLE001
            return False
        if img is None or meta.get("camera") != camera_name or img.shape != shape:
            return False
        self._ensure(img)
        self.plate = img.astype(np.float32)
        self._set_captured()
        return True

    def thumbnail(self, width: int = 320) -> np.ndarray | None:
        if not self.captured:
            return None
        p = self.filled()
        h, w = p.shape[:2]
        return cv2.resize(p, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)

    def filled(self) -> np.ndarray:
        """Plate uint8 in sensor space (exposure corrected, holes filled)."""
        if self._filled is not None:
            return self._filled
        plate = np.clip(self.plate * self._gain, 0, 255).astype(np.uint8)
        holes = (self.seen == 0).astype(np.uint8)
        if holes.any():
            h, w = holes.shape
            s = 6
            small = cv2.resize(plate, (w // s, h // s), interpolation=cv2.INTER_AREA)
            sh = cv2.dilate(cv2.resize(holes, (w // s, h // s), interpolation=cv2.INTER_NEAREST), np.ones((3, 3), np.uint8))
            painted = cv2.GaussianBlur(cv2.inpaint(small, sh * 255, 5, cv2.INPAINT_TELEA), (0, 0), 1.5)
            up = cv2.resize(painted, (w, h), interpolation=cv2.INTER_LINEAR)
            hm = cv2.GaussianBlur(holes.astype(np.float32), (0, 0), 6)
            plate = cv2.blendLinear(plate, up, 1.0 - hm, hm)
        self._filled = plate
        return plate


class Harmonizer:
    """Makes the saved background match the live image (local light + noise)."""

    def __init__(self) -> None:
        self._corr: np.ndarray | None = None
        self.sigma = 1.5
        self._noise: list[tuple[np.ndarray, np.ndarray]] = []
        self._i = 0
        self._tick = 0

    def _noise_for(self, shape: tuple[int, ...]) -> tuple[np.ndarray, np.ndarray]:
        if not self._noise or self._noise[0][0].shape != shape:
            rng = np.random.default_rng(3)
            self._noise = []
            for _ in range(6):
                n = rng.normal(0, 1.0, shape) * 16  # fixed scale; adjusted with alpha
                self._noise.append((np.clip(n, 0, 255).astype(np.uint8), np.clip(-n, 0, 255).astype(np.uint8)))
        self._i = (self._i + 1) % len(self._noise)
        return self._noise[self._i]

    def _estimate_noise(self, frame: np.ndarray, busy: np.ndarray) -> None:
        h, w = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
        hp = gray - cv2.GaussianBlur(gray, (0, 0), 1.0)
        ok = cv2.resize(busy, (w, h), interpolation=cv2.INTER_NEAREST) < 0.05
        # Only flat areas (edges are not noise).
        flat = ok & (np.abs(cv2.Laplacian(cv2.GaussianBlur(gray, (0, 0), 2), cv2.CV_32F)) < 1.5)
        vals = np.abs(hp[flat])
        if vals.size > 2000:
            s = float(np.clip(1.4826 * np.median(vals) * 1.6, 0.6, 6.0))
            self.sigma = 0.8 * self.sigma + 0.2 * s

    def apply(self, frame: np.ndarray, plate: np.ndarray, busy: np.ndarray) -> np.ndarray:
        """frame/plate in view space (uint8); busy = person ∪ changes (float). Returns the corrected plate."""
        self._tick += 1
        h, w = frame.shape[:2]
        sw, sh = w // 16, h // 16
        fs = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
        ps = cv2.resize(plate, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
        b = cv2.resize(busy, (sw, sh), interpolation=cv2.INTER_AREA)
        valid = (cv2.dilate(b, np.ones((5, 5), np.uint8)) < 0.05).astype(np.float32)
        # Normalized interpolation: the difference measured around is "diffused" into the hole.
        num = cv2.GaussianBlur((fs - ps) * valid[..., None], (0, 0), 5)
        den = cv2.GaussianBlur(valid, (0, 0), 5)[..., None]
        corr = np.where(den > 0.02, num / np.maximum(den, 1e-3), 0.0).astype(np.float32)
        corr = np.clip(corr, -45, 45)
        self._corr = corr if self._corr is None or self._corr.shape != corr.shape else 0.75 * self._corr + 0.25 * corr
        if self._tick % 30 == 1:
            self._estimate_noise(frame, b)
        # Correction in uint8 at low resolution, then upscaled (much cheaper than in float).
        pos = cv2.resize(np.clip(self._corr, 0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
        neg = cv2.resize(np.clip(-self._corr, 0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
        out = cv2.subtract(cv2.add(plate, pos), neg)
        npos, nneg = self._scaled_noise(out.shape)
        return cv2.subtract(cv2.add(out, npos), nneg)

    def _scaled_noise(self, shape: tuple[int, ...]) -> tuple[np.ndarray, np.ndarray]:
        """Noise already scaled to the current sigma (recomputed only if the sigma changes)."""
        k = round(self.sigma * 4) / 4
        cache = getattr(self, "_scaled", None)
        if cache is None or cache[0] != k or cache[1][0][0].shape != shape:
            base = [self._noise_for(shape) for _ in range(4)]
            scaled = [(cv2.convertScaleAbs(p, alpha=k / 16), cv2.convertScaleAbs(n, alpha=k / 16)) for p, n in base]
            self._scaled = cache = (k, scaled)
        self._i = (self._i + 1) % len(cache[1])
        return cache[1][self._i]


_SMALL: dict = {}


def _small_plate(plate: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """Downscaled plate, cached while the plate (object) does not change."""
    key = (id(plate), size)
    if _SMALL.get("key") != key:
        _SMALL["key"] = key
        _SMALL["ref"] = plate  # keeping the reference prevents another array from reusing the id
        _SMALL["img"] = cv2.resize(plate, size, interpolation=cv2.INTER_AREA)
    return _SMALL["img"]


def change_mask(frame: np.ndarray, plate: np.ndarray, threshold: float = 28.0) -> np.ndarray:
    """Float32 [0,1] mask of what differs from the captured background (person, shadow...)."""
    h, w = frame.shape[:2]
    s = 4
    f = cv2.GaussianBlur(cv2.resize(frame, (w // s, h // s), interpolation=cv2.INTER_AREA), (0, 0), 1.2)
    p = _small_plate(plate, (w // s, h // s))
    d3 = cv2.absdiff(f, p)
    d = cv2.max(cv2.max(d3[..., 0], d3[..., 1]), d3[..., 2]).astype(np.float32)
    m = np.clip((d - threshold) / 25.0, 0, 1)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    return cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)


def person_mask(seg: np.ndarray, change: np.ndarray | None) -> np.ndarray:
    """Joins the segmentation with the changes near the person (whole body, shadow)."""
    if change is None:
        return seg
    h, w = seg.shape
    small = cv2.resize((seg > 0.3).astype(np.uint8), (w // 8, h // 8), interpolation=cv2.INTER_AREA)
    near = cv2.dilate(small, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    near = cv2.resize(near.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    return np.maximum(seg, cv2.multiply(change, near))


def compose_background(frame: np.ndarray, mask: np.ndarray, plate: np.ndarray, change: np.ndarray | None) -> np.ndarray:
    """Real camera where nothing is new; plate where the person or any change is."""
    h, w = mask.shape
    small = cv2.resize(mask, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    if change is not None:
        small = np.maximum(small, cv2.resize(change, (w // 4, h // 4), interpolation=cv2.INTER_AREA))
    small = cv2.dilate(small, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    small = np.clip(cv2.GaussianBlur(small, (0, 0), 2.5) * 1.4, 0, 1)
    md = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.blendLinear(frame, plate, cv2.subtract(1.0, md), md)
