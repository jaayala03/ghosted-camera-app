"""Hand gestures (offline, MediaPipe): raise your open palm, or cover your face with your hands.

Runs in its own thread on a few frames per second, so it never slows the video down. A gesture has
to be held for a moment, and released before it can fire again.
"""
from __future__ import annotations

import threading
import time
from typing import Callable

import cv2
import numpy as np

from .config import MODELS_DIR
from .i18n import register, tr

register({"Could not start the gestures: {e}": "No se pudieron iniciar los gestos: {e}"})

GESTURE_MODEL = MODELS_DIR / "gesture_recognizer.task"
FACE_MODEL = MODELS_DIR / "blaze_face_short_range.tflite"
WIDTH = 640  # everything is measured in a frame of this width
CROP = 560  # analysis width of the area around the person


class Holder:
    """Fires once a gesture has been seen for "hold" seconds; needs RELEASE seconds without it to fire again."""

    RELEASE, GAP = 0.6, 0.35

    def __init__(self, hold: float) -> None:
        self.hold = hold
        self.since: float | None = None
        self.last = -10.0
        self.armed = True

    def update(self, seen: bool, now: float) -> bool:
        if seen:
            if self.since is None or now - self.last > self.GAP:  # short misses don't restart the count
                self.since = now
            self.last = now
            if self.armed and now - self.since >= self.hold:
                self.armed = False
                return True
        elif now - self.last > self.RELEASE:
            self.armed, self.since = True, None
        return False


class Detector:
    """One frame → which gestures are visible. Keeps where the face was before the hands covered it."""

    def __init__(self) -> None:
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        self._mp = mp
        # Model contents instead of paths: MediaPipe can't open some paths with accents.
        base = lambda p: mp_python.BaseOptions(model_asset_buffer=p.read_bytes())  # noqa: E731
        self._hands = vision.GestureRecognizer.create_from_options(
            vision.GestureRecognizerOptions(base_options=base(GESTURE_MODEL), running_mode=vision.RunningMode.VIDEO, num_hands=2,
                                           min_hand_detection_confidence=0.4)
        )
        self._faces = vision.FaceDetector.create_from_options(
            vision.FaceDetectorOptions(base_options=base(FACE_MODEL), running_mode=vision.RunningMode.VIDEO,
                                       min_detection_confidence=0.6)
        )
        self._ts = 0
        self._face: tuple[float, float, float, float] | None = None  # x, y, w, h
        self._face_at = -10.0
        self._hand_at = -10.0  # last time a hand was at the face
        self._crop: tuple[int, int, int, int] | None = None  # x, y, width, height around the person
        self._look = 0  # which part of the frame to search for the face

    def __call__(self, bgr: np.ndarray, now: float) -> set[str]:
        W, H = WIDTH, int(bgr.shape[0] * WIDTH / bgr.shape[1])
        self._ts += 100
        # The face model sees a small image: give it a square (where the face was, or each part in turn).
        if self._face is not None and now - self._face_at < 1.0:
            cx = self._face[0] + self._face[2] / 2
        else:
            self._look = (self._look + 1) % 3
            cx = (W / 2, H / 2, W - H / 2)[self._look]
        fx = int(np.clip(cx - H / 2, 0, max(0, W - H)))
        found_faces = self._faces.detect_for_video(self._part(bgr, (fx, 0, min(W, H), H), 256), self._ts).detections
        k = min(W, H) / 256
        faces = [(fx + b.origin_x * k, b.origin_y * k, b.width * k, b.height * k) for b in (d.bounding_box for d in found_faces)]
        # Hands look tiny in the full frame: search around the person.
        x0, y0, cw, ch = self._crop or (0, 0, W, H)
        res = self._hands.recognize_for_video(self._part(bgr, (x0, y0, cw, ch), CROP), self._ts)
        hands = [np.float32([[x0 + p.x * cw, y0 + p.y * ch] for p in lm]) for lm in res.hand_landmarks]

        near = None  # around the face
        if self._face is not None and now - self._face_at < 6.0:
            x, y, w, h = self._face
            near = (x - 0.25 * w, y - 0.25 * h, 1.5 * w, 1.5 * h)
        found = set()
        for pts, gest in zip(hands, res.gestures):
            wrist, tip = pts[0], pts[12]
            raised = wrist[1] - tip[1] > 0.1 * H  # upright and not far away
            if near is not None and self._covered(near, [pts]) > 0.12:
                self._hand_at = now  # a hand on the face is not a raised palm
            elif gest and gest[0].category_name == "Open_Palm" and gest[0].score > 0.55 and raised:
                found.add("palm")

        if near is not None:
            cx, cy = x + w / 2, y + h / 2
            hidden = not any(b[0] < cx < b[0] + b[2] and b[1] < cy < b[1] + b[3] for b in faces)
            # The hands model often loses a hand on top of a face (skin on skin). What it does see is the hand
            # arriving; if then there is no face, it is covered. Turning your head has no hand arriving.
            if self._covered(self._face, hands) > 0.45 or (hidden and now - self._hand_at < 3.0 and not found):
                found = {"cover"}
        if faces and "cover" not in found:
            box = max(faces, key=lambda b: b[2])
            if self._covered(box, hands) < 0.1:  # a clear view of the face
                self._face, self._face_at = box, now
                self._aim(box, W, H)
        return found

    def _part(self, bgr: np.ndarray, area: tuple[int, int, int, int], width: int):
        """Area (in WIDTH units) of the full-resolution frame, as a MediaPipe image."""
        k = bgr.shape[1] / WIDTH
        x, y, w, h = area
        part = bgr[int(y * k) : int((y + h) * k), int(x * k) : int((x + w) * k)]
        part = cv2.resize(part, (width, int(width * h / w)), interpolation=cv2.INTER_AREA)
        return self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=cv2.cvtColor(part, cv2.COLOR_BGR2RGB))

    def _aim(self, face: tuple[float, float, float, float], W: int, H: int) -> None:
        """Centers the hands area on the person. It only moves when needed (tracking likes a still image)."""
        x, y, w, h = face
        cw = int(min(W, max(6.5 * w, 0.4 * W)))
        ch = int(min(H, cw * 0.75))
        nx = int(np.clip(x + w / 2 - cw / 2, 0, W - cw))
        ny = int(np.clip(y + h / 2 - ch * 0.45, 0, H - ch))
        c = self._crop
        if c is None or abs(cw - c[2]) > 0.2 * cw or max(abs(nx - c[0]), abs(ny - c[1])) > 0.1 * cw:
            self._crop = (nx, ny, cw, ch)

    @staticmethod
    def _covered(box: tuple[float, float, float, float], hands: list[np.ndarray]) -> float:
        """Fraction of the face box under the hands."""
        x, y, w, h = box
        m = np.zeros((40, 40), np.uint8)
        for pts in hands:
            q = (pts - np.float32([x, y])) * np.float32([40 / max(w, 1), 40 / max(h, 1)])
            cv2.fillConvexPoly(m, cv2.convexHull(q).astype(np.int32), 1)
        return float(m.mean())

    def close(self) -> None:
        self._hands.close()
        self._faces.close()


class GestureWatcher(threading.Thread):
    INTERVAL = 0.1

    def __init__(self, on_gesture: Callable[[str], None], on_error: Callable[[str], None]) -> None:
        super().__init__(daemon=True)
        self.on_gesture = on_gesture
        self.on_error = on_error
        self._frame: np.ndarray | None = None
        self._new = threading.Event()
        self._quit = False

    def push(self, frame: np.ndarray) -> None:
        self._frame = frame
        self._new.set()

    def stop(self) -> None:
        self._quit = True
        self._new.set()

    def run(self) -> None:
        try:
            det = Detector()
        except Exception as e:  # noqa: BLE001
            self.on_error(tr("Could not start the gestures: {e}").format(e=e))
            return
        holders = {"palm": Holder(0.7), "cover": Holder(0.9)}
        while not self._quit:
            if not self._new.wait(0.5):
                continue
            self._new.clear()
            frame, t0 = self._frame, time.monotonic()
            if self._quit or frame is None:
                continue
            seen = det(frame, t0)
            for name, holder in holders.items():
                if holder.update(name in seen, t0):
                    self.on_gesture(name)
            time.sleep(max(0.0, self.INTERVAL - (time.monotonic() - t0)))
        det.close()
