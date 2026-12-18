"""Person segmentation with MediaPipe Tasks (selfie_segmenter)."""
from __future__ import annotations

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from .config import SEG_MODEL


class PersonSegmenter:
    def __init__(self) -> None:
        opts = vision.ImageSegmenterOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(SEG_MODEL)),
            running_mode=vision.RunningMode.VIDEO,
            output_confidence_masks=True,
            output_category_mask=False,
        )
        self._seg = vision.ImageSegmenter.create_from_options(opts)
        self._ts = 0
        self._prev: np.ndarray | None = None

    def __call__(self, frame_bgr: np.ndarray, out_size: tuple[int, int] | None = None) -> np.ndarray:
        """Float32 mask in [0,1] (1 = person) of size out_size (w, h) or of the frame."""
        h, w = frame_bgr.shape[:2]
        iw = 640
        small = cv2.resize(frame_bgr, (iw, int(h * iw / w)), interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        self._ts += 33
        res = self._seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), self._ts)
        masks = res.confidence_masks
        m = masks[-1].numpy_view() if masks else np.zeros(small.shape[:2], np.float32)
        m = np.ascontiguousarray(m, dtype=np.float32)
        if m.ndim == 3:
            m = m[..., 0]
        ow, oh = out_size or (w, h)
        m = cv2.resize(m, (ow, oh), interpolation=cv2.INTER_LINEAR)
        # Temporal smoothing to avoid flicker at the edges.
        if self._prev is not None and self._prev.shape == m.shape:
            m = 0.65 * m + 0.35 * self._prev
        self._prev = m
        return np.clip((m - 0.35) / 0.4, 0.0, 1.0)

    def close(self) -> None:
        self._seg.close()
