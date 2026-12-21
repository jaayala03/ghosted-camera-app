"""Video thread.

Per-frame flow:
  sensor (1080p) ─► segmentation ─► auto framing (crop that follows the person)
        │                                   │
        └─► empty background (sensor) ─► view (720p) ─► harmonize ─► light/sharpness ─► blur / effect ─► output
"""
from __future__ import annotations

import os
import random
import threading
import time
from collections import deque
from enum import Enum

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from .background import BackgroundModel, Harmonizer, change_mask, compose_background, person_mask
from . import backgrounds as bg_presets
from . import effects, props
from .devices import CAPTURE_API
from .i18n import register, tr

register({
    "Could not open the camera. Is it covered or in use by another app?": "No se pudo abrir la cámara. ¿Está tapada o la usa otra aplicación?",
    "Virtual camera not available: {e}": "Cámara virtual no disponible: {e}",
    "Saved background loaded. If you moved the camera, capture it again.": "Fondo guardado cargado. Si moviste la cámara, vuelve a capturarlo.",
    "Capture the background for a flawless vanish.": "Captura el fondo para que la desaparición sea perfecta.",
    "The camera delivers {w}x{h}: auto framing will lose sharpness.": "La cámara entrega {w}x{h}: el encuadre automático perderá nitidez.",
    "Effect: {name}": "Efecto: {name}",
    "It looks like you were still in the shot. Capture again.": "Parece que aún estabas en el encuadre al capturar. Repite la captura.",
    "Background captured. Ready to vanish!": "Fondo capturado. ¡Listo para desaparecer!",
})
from .effects.base import person_box, smooth
from .enhance import Enhancer, blur_background, composite_person
from .framing import AutoFramer
from .segmentation import PersonSegmenter

OUT_W, OUT_H = 1280, 720
PROFILE = os.environ.get("MATRIX_PROFILE") == "1"


class _Prof:
    def __init__(self) -> None:
        self.acc: dict[str, float] = {}
        self.n = 0
        self.t = time.perf_counter()

    def mark(self, name: str) -> None:
        now = time.perf_counter()
        self.acc[name] = self.acc.get(name, 0.0) + (now - self.t)
        self.t = now

    def frame(self) -> None:
        self.n += 1
        self.t = time.perf_counter()
        if self.n % 60 == 0:
            print(" ".join(f"{k}={1000 * v / 60:.1f}" for k, v in self.acc.items()), flush=True)
            self.acc = {}


class State(str, Enum):
    LIVE = "live"
    VANISHING = "vanishing"
    GONE = "gone"
    RETURNING = "returning"
    CAPTURING = "capturing"


def to_qimage(bgr: np.ndarray) -> QImage:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888).copy()


class FrameGrabber(threading.Thread):
    """Reads the camera in its own thread (MJPG decoding doesn't slow down processing)."""

    def __init__(self, cap: cv2.VideoCapture) -> None:
        super().__init__(daemon=True)
        self.cap = cap
        self.frame: np.ndarray | None = None
        self.seq = 0
        self.running = True
        self.cond = threading.Condition()

    def run(self) -> None:
        while self.running:
            ok, f = self.cap.read()
            if not ok:
                time.sleep(0.01)
                continue
            with self.cond:
                self.frame = f
                self.seq += 1
                self.cond.notify_all()

    def next(self, last: int, timeout: float = 0.5) -> tuple[np.ndarray | None, int]:
        with self.cond:
            self.cond.wait_for(lambda: self.seq != last, timeout)
            return self.frame, self.seq


class VideoEngine(QThread):
    frame_ready = Signal(QImage)
    status = Signal(str, float, float)  # state, fps, zoom
    countdown = Signal(float)
    background_changed = Signal(object)
    message = Signal(str, str)
    effect_started = Signal(str, str, float)  # effect, "out" | "in", seconds

    CAPTURE_DELAY = 5.0
    CAPTURE_FRAMES = 20
    HISTORY_SECONDS = 5.0

    def __init__(self, cam_index: int, cam_name: str, width: int, height: int, fps: int, mirror: bool, virtual_cam: bool) -> None:
        super().__init__()
        self.cam_index = cam_index
        self.cam_name = cam_name
        self.size = (width, height)
        self.fps = fps
        self.mirror = mirror
        self.virtual_cam = virtual_cam
        self.state = State.LIVE
        self._running = True
        self._cmd: list[str] = []
        # Settings the GUI can change live.
        self.effect_key = "matrix"  # or "random"
        self.effect_seconds = 3.0
        self.return_seconds = 2.5
        self.show_mask = False
        self.auto_frame = True
        self.zoom_max = 1.6
        self.bg_mode = "real"  # real | blur | auto | <built-in> | image
        self.bg_image: np.ndarray | None = None  # 1280x720 virtual background (image modes)
        self.blur_strength = 6.0
        self.enhancer = Enhancer()
        self.preview_on = True  # False while the window is hidden (saves the image conversion)
        self.gestures = None  # gestures.GestureWatcher that gets the camera frames
        self.want_history = False  # a favorite effect replays the last seconds
        self._override: str | None = None  # effect of a favorite, instead of the selected one
        self.recorder = None  # clips.ClipRecorder that gets the output frames
        self.call_active: bool | None = None  # an app is using the virtual camera (None = unknown)
        self._planned: str | None = None  # next effect if "random" (for the automatic background)
        self._auto_from: np.ndarray | None = None  # crossfade between automatic backgrounds
        self._auto_to: np.ndarray | None = None
        self._auto_fade = 1.0
        self._auto_shown: np.ndarray | None = None
        # Last seconds of output (JPEG), for the effects that replay them (security loop, worst face).
        self._history: deque[tuple[float, bytes]] = deque(maxlen=int(self.HISTORY_SECONDS * max(fps, 15)))

    def _next_effect(self) -> str:
        if self.effect_key != "random":
            return self.effect_key
        if self._planned is None:
            self._planned = random.choice(list(effects.EFFECTS))
        return self._planned

    def _auto_background(self, key: str, dt: float) -> np.ndarray | None:
        """The effect's themed background, with a smooth crossfade when it changes."""
        theme = bg_presets.theme_for(key)
        if theme is None:  # the effect uses the real room
            self._auto_to = None
            return None
        img = bg_presets.preset(theme, OUT_W, OUT_H)
        if self._auto_to is None:
            self._auto_to, self._auto_fade = img, 1.0
        elif img is not self._auto_to:
            self._auto_from, self._auto_to, self._auto_fade = self._auto_shown, img, 0.0
        if self._auto_fade < 1.0:
            self._auto_fade = min(1.0, self._auto_fade + dt / 1.2)
            f = self._auto_fade * self._auto_fade * (3 - 2 * self._auto_fade)
            self._auto_shown = cv2.addWeighted(self._auto_from, 1 - f, self._auto_to, f, 0)
        else:
            self._auto_shown = self._auto_to
        return self._auto_shown

    def vanish(self, key: str | None = None) -> None:
        """key: a specific effect (favorites) instead of the selected one."""
        self._cmd.append(f"vanish:{key}" if key in effects.EFFECTS else "vanish")

    def come_back(self) -> None:
        self._cmd.append("return")

    def capture_background(self) -> None:
        self._cmd.append("capture")

    def clear_background(self) -> None:
        self._cmd.append("clear")

    def stop(self) -> None:
        self._running = False

    # ------------------------------------------------------------------ camera
    def _open(self) -> cv2.VideoCapture:
        # MJPG must be requested when opening: otherwise many webcams fall back to YUY2 at low fps.
        params = [
            cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"),
            cv2.CAP_PROP_FRAME_WIDTH, self.size[0],
            cv2.CAP_PROP_FRAME_HEIGHT, self.size[1],
            cv2.CAP_PROP_FPS, self.fps,
        ]
        cap = cv2.VideoCapture(self.cam_index, CAPTURE_API, params)
        if not cap.isOpened():
            cap = cv2.VideoCapture(self.cam_index, CAPTURE_API)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.size[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.size[1])
        try:  # the driver's own backlight compensation, if the camera has it
            cap.set(cv2.CAP_PROP_BACKLIGHT, 1)
        except Exception:  # noqa: BLE001
            pass
        return cap

    def _emit_bg(self, bgm: BackgroundModel) -> None:
        th = bgm.thumbnail()
        self.background_changed.emit(to_qimage(th) if th is not None else None)

    # ------------------------------------------------------------------ loop
    def run(self) -> None:  # noqa: C901
        cap = self._open()
        ok, raw = cap.read() if cap.isOpened() else (False, None)
        if not ok:
            self.message.emit(tr("Could not open the camera. Is it covered or in use by another app?"), "error")
            cap.release()
            return
        sh, sw = raw.shape[:2]
        grabber = FrameGrabber(cap)
        grabber.start()

        vcam = None
        if self.virtual_cam:
            try:
                from . import vcam as vcam_mod

                vcam = vcam_mod.open_output(OUT_W, OUT_H, self.fps)
            except Exception as e:  # noqa: BLE001
                self.message.emit(tr("Virtual camera not available: {e}").format(e=e), "warn")

        seg = PersonSegmenter()
        bgm = BackgroundModel()
        if bgm.load(self.cam_name, raw.shape):
            self.message.emit(tr("Saved background loaded. If you moved the camera, capture it again."), "info")
        else:
            self.message.emit(tr("Capture the background for a flawless vanish."), "warn")
        self._emit_bg(bgm)
        framer = AutoFramer(sw, sh, OUT_W, OUT_H)
        harm = Harmonizer()
        fx = effects.create("matrix")
        prop_layer: props.PropLayer | None = None
        enh = self.enhancer
        mask_size = (sw // 3, sh // 3)
        if sw < OUT_W:
            self.message.emit(tr("The camera delivers {w}x{h}: auto framing will lose sharpness.").format(w=sw, h=sh), "warn")

        last = time.perf_counter()
        fps_avg = float(self.fps)
        seq = 0
        prof = _Prof()
        plate_key, plate_cache = None, None
        mk = prof.mark if PROFILE else (lambda _n: None)
        call_check = 0.0
        capture_at = 0.0
        capture_frames: list[np.ndarray] = []
        capture_person = 0.0

        while self._running:
            raw, seq = grabber.next(seq)
            if raw is None:
                continue
            if PROFILE:
                prof.frame()
            if self.mirror:
                raw = cv2.flip(raw, 1)
            now = time.perf_counter()
            dt = min(0.1, now - last)
            last = now
            fps_avg = 0.92 * fps_avg + 0.08 * (1.0 / max(dt, 1e-3))

            if self.gestures is not None:
                self.gestures.push(raw)

            # ---------------- sensor
            mask_s = seg(raw, mask_size)
            mk("seg")
            effect_cmds = []
            for cmd in self._drain():
                if cmd == "capture" and self.state == State.LIVE:
                    capture_at = now + self.CAPTURE_DELAY
                    capture_frames, capture_person = [], 0.0
                    self.state = State.CAPTURING
                elif cmd == "clear":
                    bgm = BackgroundModel()
                    self._emit_bg(bgm)
                elif cmd == "return" or cmd.startswith("vanish"):
                    effect_cmds.append(cmd)  # applied in the view already
            if self.state in (State.LIVE, State.GONE, State.CAPTURING):
                bgm.update(raw, mask_s)
            mk("bglearn")
            if self.state == State.CAPTURING and capture_at - now <= 0:
                capture_frames.append(raw.copy())
                capture_person = max(capture_person, float((mask_s > 0.5).mean()))

            # ---------------- framing (frozen during the effect and the capture)
            framer.update(mask_s, dt, self.auto_frame, self.state != State.LIVE or fx.busy, self.zoom_max)
            frame_v = framer.view(raw)
            seg_v = framer.view(mask_s)
            live = self.state in (State.LIVE, State.CAPTURING) and not fx.busy
            # Read mode and image once per frame (the GUI may change both at once).
            bg_mode, bg_image = self.bg_mode, self.bg_image
            if bg_mode == "auto":  # the background follows the effect (the running one or the next)
                theme_key = fx.key if (self.state != State.LIVE or fx.busy) else self._next_effect()
                bg_image = self._auto_background(theme_key, dt)
                if bg_image is None:
                    bg_mode = "real"
            virtual = bg_image if bg_mode not in ("real", "blur") else None
            if virtual is None and bg_mode not in ("real", "blur"):
                bg_mode = "real"  # image mode without an image loaded (yet)
            # The real room (plate) is only needed for the effect, the blur or the silhouette view.
            need_bg = not live or bg_mode == "blur" or bool(effect_cmds) or self.show_mask
            plate_v = change_v = None
            mask_v = seg_v
            if need_bg:
                key = (bgm.version, framer.matrix().tobytes())
                if key != plate_key:  # reused while framing is frozen (effect)
                    plate_cache, plate_key = framer.view(bgm.filled()), key
                plate_v = plate_cache
                change_v = change_mask(frame_v, plate_v) if bgm.captured else None
                mask_v = person_mask(seg_v, change_v)
            mk("view")

            # ---------------- effect commands
            for cmd in effect_cmds:
                if cmd.startswith("vanish") and self.state in (State.LIVE, State.RETURNING):
                    self._override = cmd.partition(":")[2] or None
                    fx = effects.create(self._override or self._next_effect())
                    secs = effects.recommended_seconds(fx.key) if self._override else self.effect_seconds
                    if getattr(fx, "needs_history", False):
                        fx.history = list(self._history)
                    fx.start("out", mask_v, secs)
                    self.effect_started.emit(fx.key, "out", secs)
                    prop_layer = self._make_prop(frame_v, mask_v, getattr(fx, "prop_key", None))
                    self.state = State.VANISHING
                    self.message.emit(tr("Effect: {name}").format(name=tr(effects.EFFECTS[fx.key][0])), "ok")
                elif cmd == "return" and self.state in (State.GONE, State.VANISHING):
                    # If you turned into an object, you come back with the same effect (to undo it).
                    if self._override is None and self.effect_key not in ("random", fx.key) and prop_layer is None:
                        fx = effects.create(self.effect_key)
                    fx.start("in", mask_v, self.return_seconds)
                    self.effect_started.emit(fx.key, "in", self.return_seconds)
                    self.state = State.RETURNING

            # ---------------- light
            enh.analyze(frame_v, seg_v)
            frame_e = enh.apply(frame_v, seg_v)
            mk("light")

            live = self.state in (State.LIVE, State.CAPTURING) and not fx.busy
            if live and bg_mode == "real":
                out_v = frame_e
            else:
                if virtual is not None:
                    bg = virtual  # virtual background: what is "behind" is already perfect
                else:
                    busy = mask_v if change_v is None else np.maximum(mask_v, change_v)
                    # Live with blur there is no need to match color/noise: the blur hides it.
                    plate_e = enh.apply_lut(plate_v if live else harm.apply(frame_v, plate_v, busy))
                    bg = compose_background(frame_e, mask_v, plate_e, change_v)
                mk("bg")
                if bg_mode == "blur":
                    bg = blur_background(bg, self.blur_strength)
                if prop_layer is not None and not live:
                    # Transformations: the object takes your place while you are away.
                    pa, ps = fx.prop_state(fx.progress) if fx.mode is not None else (1.0, 1.0)
                    bg = prop_layer.apply(bg, pa, ps)
                mk("blur")
                if live:
                    out_v = composite_person(bg, frame_e, seg_v)
                else:
                    out_v, done = fx.render(frame_e, mask_v, bg, dt)
                    if fx.mode is None:
                        if self.state == State.VANISHING:
                            self.state = State.GONE
                        elif self.state == State.RETURNING and done:
                            self.state = State.LIVE
                            prop_layer = None
                            self._planned = None  # random: the next one will be different

            if self.state == State.LIVE and live and (self.want_history or effects.needs_history(self._next_effect())):
                ok_j, jpg = cv2.imencode(".jpg", out_v, [cv2.IMWRITE_JPEG_QUALITY, 90])
                if ok_j:
                    self._history.append((now, jpg.tobytes()))
            elif self.state == State.LIVE and live and self._history:
                self._history.clear()

            # ---------------- background capture
            preview = out_v
            if self.state == State.CAPTURING:
                self.countdown.emit(max(0.0, capture_at - now))
                if len(capture_frames) >= self.CAPTURE_FRAMES:
                    bgm.capture(capture_frames)
                    bgm.save(self.cam_name)
                    self._emit_bg(bgm)
                    self.state = State.LIVE
                    self.countdown.emit(-1)
                    if capture_person > 0.01:
                        self.message.emit(tr("It looks like you were still in the shot. Capture again."), "warn")
                    else:
                        self.message.emit(tr("Background captured. Ready to vanish!"), "ok")

            if self.show_mask:
                tint = cv2.merge([np.zeros_like(mask_v), mask_v * 140, mask_v * 40]).astype(np.uint8)
                preview = cv2.add(preview, tint)

            if vcam is not None:
                try:
                    vcam.send(out_v)
                except Exception:  # noqa: BLE001
                    pass
                if vcam.knows_receiver:
                    if now >= call_check:
                        call_check = now + 10.0
                        self.call_active = vcam.refresh()
                    elif vcam.connected:
                        self.call_active = True
            rec = self.recorder
            if rec is not None:
                rec.push(out_v, now)

            mk("fx")
            if self.preview_on:
                self.frame_ready.emit(to_qimage(preview))
            mk("emit")
            self.status.emit(self.state.value, fps_avg, framer.zoom)

        grabber.running = False
        grabber.join(1.0)
        cap.release()
        seg.close()
        if vcam is not None:
            vcam.close()

    def _make_prop(self, frame: np.ndarray, mask: np.ndarray, key: str | None) -> props.PropLayer | None:
        """Object that takes the person's place (the carton carries their face)."""
        if not key:
            return None
        H, W = mask.shape
        b = person_box(mask)
        if b is None:
            top, bottom, cx = int(H * 0.3), H - 1, W / 2
        else:
            top, bottom, _, _, cx = b
        ph = max(1, bottom - top)
        face = None
        if key == "milk" and b is not None:
            fs = int(np.clip(ph * 0.34, 60, H * 0.45))
            x0, y0 = int(max(0, cx - fs / 2)), int(max(0, top - fs * 0.05))
            face = frame[y0 : y0 + int(fs * 1.1), x0 : x0 + fs].copy()
        img = props.make(key, face)
        if img is None:
            return None
        height = float(np.clip(ph * 0.55, H * 0.28, H * 0.62))
        base = min(H * 0.985, bottom + ph * 0.02)
        return props.PropLayer(img, frame.shape, cx, base, height)

    def _drain(self) -> list[str]:
        cmds, self._cmd = self._cmd, []
        return cmds
