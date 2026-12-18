"""Image enhancement: auto lighting, white balance, fill light and sharpening."""
from __future__ import annotations

import math

import cv2
import numpy as np


class Enhancer:
    """Computes a smooth color curve every few frames and applies it with a LUT (very cheap)."""

    def __init__(self) -> None:
        self.gains = np.ones(3, np.float32)
        self.gamma = 1.0
        self.fill = 0.0
        self.lut = self._build()
        self.fill_lut = self._fill_curve(0.6)
        self._tick = 0
        self.auto_light = True
        self.fill_light = True
        self.sharpen = True

    # ------------------------------------------------------------------ analysis
    def analyze(self, frame: np.ndarray, person: np.ndarray) -> None:
        self._tick += 1
        if self._tick % 4:
            return
        if not self.auto_light:
            target_g, target_gamma, target_fill = np.ones(3, np.float32), 1.0, 0.0
        else:
            small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32)
            m = cv2.resize(person, (160, 90), interpolation=cv2.INTER_AREA)
            luma = small @ np.array([0.114, 0.587, 0.299], np.float32)
            # "Gray world" white balance over midtones (ignores blown-out windows and shadows).
            mid = (luma > 30) & (luma < 225)
            if mid.sum() > 200:
                means = small[mid].mean(axis=0) + 1.0
                g = means.mean() / means
                target_g = np.clip(1.0 + 0.6 * (g - 1.0), 0.82, 1.22).astype(np.float32)
            else:
                target_g = self.gains
            scene = float(luma.mean())
            w = float(m.sum())
            subject = float((luma * m).sum() / w) if w > 30 else scene
            # Exposure meant for the person, not for the window behind.
            ref = 0.75 * subject + 0.25 * scene
            # Exponent p such that ref^p = 125 (p < 1 brightens).
            target_gamma = math.log(125 / 255) / math.log(max(ref, 8) / 255)
            target_gamma = float(np.clip(target_gamma, 0.42, 1.35))
            # Backlight: the scene is much brighter than the person → fill light.
            gap = scene - subject
            target_fill = float(np.clip((gap - 10) / 70, 0, 0.7)) if (self.fill_light and w > 30) else 0.0
        k = 0.25
        self.gains = (1 - k) * self.gains + k * target_g
        self.gamma = (1 - k) * self.gamma + k * target_gamma
        self.fill = (1 - k) * self.fill + k * target_fill
        self.lut = self._build()

    def _build(self) -> np.ndarray:
        x = np.arange(256, dtype=np.float32) / 255.0
        chans = []
        for g in self.gains:
            y = np.clip(x * g, 0, 1) ** self.gamma
            y = 0.85 * y + 0.15 * (0.5 - 0.5 * np.cos(np.pi * y))  # soft contrast (S curve)
            chans.append(np.clip(y * 255, 0, 255))
        return np.stack(chans, axis=1).astype(np.uint8).reshape(1, 256, 3)

    @staticmethod
    def _fill_curve(gamma: float) -> np.ndarray:
        x = np.arange(256, dtype=np.float32) / 255.0
        return np.clip((x**gamma) * 255, 0, 255).astype(np.uint8)

    # ------------------------------------------------------------------ apply
    def apply_lut(self, img: np.ndarray) -> np.ndarray:
        return cv2.LUT(img, self.lut)

    def apply(self, frame: np.ndarray, person: np.ndarray) -> np.ndarray:
        out = cv2.LUT(frame, self.lut)
        if self.fill > 0.03:
            lifted = cv2.LUT(out, self.fill_lut)
            a = cv2.GaussianBlur(cv2.resize(person, (person.shape[1] // 4, person.shape[0] // 4)), (0, 0), 3)
            a = cv2.resize(a, (frame.shape[1], frame.shape[0])) * self.fill
            out = cv2.blendLinear(out, lifted, 1.0 - a, a)
        if self.sharpen:
            blur = cv2.GaussianBlur(out, (0, 0), 1.3)
            out = cv2.addWeighted(out, 1.45, blur, -0.45, 0)
        return out


def blur_background(img: np.ndarray, strength: float) -> np.ndarray:
    """Fast lens-like blur (done at low resolution)."""
    h, w = img.shape[:2]
    small = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), max(0.5, strength))
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


def composite_person(bg: np.ndarray, person_img: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Sharp person over a background (with a soft edge)."""
    h, w = mask.shape
    a = cv2.resize(mask, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    # Tighten the edge: avoids the halo of the real background (e.g. a white wall) around the hair.
    a = cv2.erode(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    a = np.clip((cv2.GaussianBlur(a, (0, 0), 1.5) - 0.1) * 1.25, 0, 1)
    a = cv2.resize(a, (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.blendLinear(bg, person_img, cv2.subtract(1.0, a), a)
