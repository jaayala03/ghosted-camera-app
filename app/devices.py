"""Camera and microphone enumeration (Windows, Linux and macOS)."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import cv2

if sys.platform == "win32":
    CAPTURE_API = cv2.CAP_DSHOW
elif sys.platform == "darwin":
    CAPTURE_API = cv2.CAP_AVFOUNDATION
else:
    CAPTURE_API = cv2.CAP_V4L2

VIRTUAL_HINTS = ("ghosted camera", "obs virtual", "obs-camera", "unity video capture", "virtual cam", "loopback", "dummy video")


@dataclass
class Camera:
    index: int  # index for cv2.VideoCapture(index, CAPTURE_API)
    name: str

    @property
    def is_virtual(self) -> bool:
        n = self.name.lower()
        return any(h in n for h in VIRTUAL_HINTS)


def _probe(n: int = 5) -> list[Camera]:
    cams = []
    for i in range(n):
        cap = cv2.VideoCapture(i, CAPTURE_API)
        if cap.isOpened():
            cams.append(Camera(i, f"Camera {i + 1}"))
        cap.release()
    return cams


def _linux_cameras() -> list[Camera]:
    cams = []
    for d in sorted(Path("/sys/class/video4linux").glob("video*"), key=lambda p: int(p.name[5:] or 0)):
        try:
            if (d / "index").exists() and (d / "index").read_text().strip() != "0":
                continue  # metadata nodes of the same camera
            cams.append(Camera(int(d.name[5:]), (d / "name").read_text().strip()))
        except (OSError, ValueError):
            continue
    return cams


def list_cameras() -> list[Camera]:
    """Physical cameras. On Windows the DirectShow order matches OpenCV's CAP_DSHOW indices."""
    cams: list[Camera] = []
    if sys.platform == "win32":
        try:
            from pygrabber.dshow_graph import FilterGraph

            cams = [Camera(i, n) for i, n in enumerate(FilterGraph().get_input_devices())]
        except Exception:  # noqa: BLE001
            cams = _probe()
    elif sys.platform.startswith("linux"):
        cams = _linux_cameras() or _probe()
    else:
        cams = _probe()
    return [c for c in cams if not c.is_virtual]


def list_microphones() -> list[tuple[int, str]]:
    import sounddevice as sd

    out: list[tuple[int, str]] = []
    try:
        default_api = sd.default.hostapi
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0 and d["hostapi"] == default_api:
                out.append((i, d["name"]))
    except Exception:  # noqa: BLE001
        pass
    return out
