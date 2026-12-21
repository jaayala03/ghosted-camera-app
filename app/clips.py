"""Clip recorder: saves what the call sees (video only, no audio) as an MP4 or a GIF.

The engine pushes every output frame; a writer thread encodes them with a constant frame rate, so
the clip keeps real time even if the camera slows down. Nothing leaves the computer.
"""
from __future__ import annotations

import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from .i18n import register, tr

register({
    "Could not write the video file.": "No se pudo escribir el archivo de video.",
    "The clip is empty.": "El clip está vacío.",
})

FORMATS = {"mp4": "MP4", "gif": "GIF"}
MAX_SECONDS = {"mp4": 60.0, "gif": 15.0}
MP4_FPS = 30
GIF_FPS, GIF_SIZE = 12, (480, 270)


def default_dir() -> Path:
    from PySide6.QtCore import QStandardPaths

    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
    return Path(base or Path.home()) / "Ghosted"


def new_path(folder: Path, fmt: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stem = time.strftime("Ghosted-%Y-%m-%d-%H%M%S")
    path, n = folder / f"{stem}.{fmt}", 2
    while path.exists():
        path, n = folder / f"{stem}-{n}.{fmt}", n + 1
    return path


# ---------------------------------------------------------------------- encoders
class _CvWriter:
    """MPEG-4 (Linux/macOS without ffmpeg)."""

    def __init__(self, path: Path, size: tuple[int, int]) -> None:
        self.w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), MP4_FPS, size)
        if not self.w.isOpened():
            raise OSError(tr("Could not write the video file."))

    def write(self, frame: np.ndarray) -> None:
        self.w.write(frame)

    def close(self) -> None:
        self.w.release()


class _FfmpegWriter:
    """H.264 with the system's ffmpeg (Linux/macOS: OpenCV has no H.264 encoder there)."""

    def __init__(self, exe: str, path: Path, size: tuple[int, int]) -> None:
        self.p = subprocess.Popen(
            [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}",
             "-r", str(MP4_FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
            stdin=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )

    def write(self, frame: np.ndarray) -> None:
        self.p.stdin.write(np.ascontiguousarray(frame).data)

    def close(self) -> None:
        self.p.stdin.close()
        if self.p.wait(30) != 0:
            raise OSError(tr("Could not write the video file."))


class _GifWriter:
    """Keeps small frames in memory and encodes them at the end."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.frames: list[np.ndarray] = []

    def write(self, frame: np.ndarray) -> None:
        self.frames.append(cv2.cvtColor(cv2.resize(frame, GIF_SIZE, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))

    def close(self) -> None:
        save_gif(self.path, self.frames, GIF_FPS)


def save_gif(path: Path, frames: list[np.ndarray], fps: int, colors: int = 128) -> None:
    """RGB frames → looping GIF."""
    from PIL import Image

    if not frames:
        raise OSError(tr("The clip is empty."))
    imgs = [Image.fromarray(f).quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
    # GIF delays are in hundredths of a second: spread the rounding so the total length is right.
    ends = [round(100 * (i + 1) / fps) for i in range(len(imgs))]
    delays = [10 * (b - a) for a, b in zip([0] + ends, ends)]
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=delays, loop=0, optimize=False)


def _open_writer(path: Path, fmt: str, size: tuple[int, int]):
    if fmt == "gif":
        return _GifWriter(path)
    if sys.platform == "win32":
        from .mp4_windows import Mp4Writer

        return Mp4Writer(path, size, MP4_FPS)
    ffmpeg = shutil.which("ffmpeg")
    return _FfmpegWriter(ffmpeg, path, size) if ffmpeg else _CvWriter(path, size)


# ---------------------------------------------------------------------- watermark
def watermark(text: str, height: int = 40) -> np.ndarray:
    """Small "logo + text" pill as straight-alpha BGRA. Call it from the GUI thread."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter

    from . import brand

    font = QFont("Segoe UI")
    font.setPixelSize(int(height * 0.44))
    font.setBold(True)
    width = QFontMetrics(font).horizontalAdvance(text) + int(height * 1.45)
    img = QImage(width, height, QImage.Format.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(10, 11, 16, 165))
    p.drawRoundedRect(QRectF(0, 0, width, height), height / 2, height / 2)
    logo = int(height * 0.65)
    p.drawPixmap(int(height * 0.25), (height - logo) // 2, brand.logo_pixmap(logo))
    p.setFont(font)
    p.setPen(QColor(255, 255, 255, 235))
    p.drawText(QRectF(height * 1.05, 0, width, height), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
    p.end()
    return np.frombuffer(img.constBits(), np.uint8).reshape(height, img.bytesPerLine() // 4, 4)[:, :width].copy()


def stamp(frame: np.ndarray, mark: np.ndarray, margin: int = 18) -> np.ndarray:
    """Copy of the frame with the watermark at the bottom right."""
    h, w = mark.shape[:2]
    H, W = frame.shape[:2]
    y, x = H - h - margin, W - w - margin
    if y < 0 or x < 0:
        return frame
    out = frame.copy()
    a = mark[..., 3:4].astype(np.float32) / 255.0
    roi = out[y : y + h, x : x + w]
    roi[:] = (roi * (1.0 - a) + mark[..., :3] * a).astype(np.uint8)
    return out


# ---------------------------------------------------------------------- recorder
class ClipRecorder(threading.Thread):
    """push() from the video thread; on_done(path, seconds, error) is called from the writer thread."""

    def __init__(self, path: Path, fmt: str, on_done: Callable[[str, float, str], None], mark: np.ndarray | None = None) -> None:
        super().__init__(daemon=True)
        self.path = path
        self.fmt = fmt
        self.fps = GIF_FPS if fmt == "gif" else MP4_FPS
        self.max_seconds = MAX_SECONDS[fmt]
        self.mark = mark
        self.on_done = on_done
        self.seconds = 0.0
        self._t0: float | None = None
        self._q: queue.Queue = queue.Queue(maxsize=30)
        self._stopping = False

    @property
    def full(self) -> bool:
        return self.seconds >= self.max_seconds

    def push(self, frame: np.ndarray, now: float) -> None:
        if self._stopping or self.full:
            return
        if self._t0 is None:
            self._t0 = now
        try:
            self._q.put_nowait((frame, now - self._t0))
            self.seconds = now - self._t0
        except queue.Full:  # slow disk: skip the frame (the previous one lasts longer)
            pass

    def stop(self) -> None:
        self._stopping = True

    def run(self) -> None:
        writer, written, error = None, 0, ""
        try:
            while True:
                try:
                    frame, t = self._q.get(timeout=0.1)
                except queue.Empty:
                    if self._stopping:
                        break
                    continue
                if writer is None:
                    writer = _open_writer(self.path, self.fmt, (frame.shape[1], frame.shape[0]))
                due = int(min(t, self.max_seconds) * self.fps) + 1  # frames the clip should have by now
                if due <= written:
                    continue
                if self.mark is not None:
                    frame = stamp(frame, self.mark)
                while written < due:
                    writer.write(frame)
                    written += 1
            if writer is None:
                raise OSError(tr("The clip is empty."))
        except Exception as e:  # noqa: BLE001
            error = str(e) or type(e).__name__
        self._stopping = True
        if writer is not None:
            try:
                writer.close()
                if not self.path.exists() or self.path.stat().st_size == 0:
                    raise OSError(tr("Could not write the video file."))
            except Exception as e:  # noqa: BLE001
                error = error or str(e) or type(e).__name__
        self.on_done(str(self.path), written / self.fps, error)
