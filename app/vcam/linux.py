"""Linux virtual camera: writes YUYV frames to a v4l2loopback device.

Setup (once):  sudo modprobe v4l2loopback devices=1 exclusive_caps=1 card_label="Ghosted Camera"
"""
from __future__ import annotations

import fcntl
import os
import struct
from pathlib import Path

import cv2
import numpy as np

from ..i18n import tr
from . import DEVICE_NAME, Output, VirtualCamError

V4L2_BUF_TYPE_VIDEO_OUTPUT = 2
V4L2_FIELD_NONE = 1
V4L2_COLORSPACE_SRGB = 8
V4L2_PIX_FMT_YUYV = int.from_bytes(b"YUYV", "little")
FORMAT_SIZE = 208 if struct.calcsize("P") == 8 else 204  # sizeof(struct v4l2_format)
VIDIOC_S_FMT = (3 << 30) | (FORMAT_SIZE << 16) | (ord("V") << 8) | 5


def loopback_devices() -> list[tuple[str, str]]:
    """(path, name) of every v4l2loopback device."""
    out = []
    for d in sorted(Path("/sys/class/video4linux").glob("video*")):
        try:
            name = (d / "name").read_text().strip()
            driver = os.path.basename(os.path.realpath(d / "device" / "driver")) if (d / "device" / "driver").exists() else ""
        except OSError:
            continue
        if "v4l2loopback" in driver or "loopback" in name.lower() or "dummy" in name.lower() or name == DEVICE_NAME:
            out.append((f"/dev/{d.name}", name))
    return out


class V4L2Output(Output):
    def __init__(self, width: int, height: int, fps: int) -> None:
        devs = loopback_devices()
        if not devs:
            raise VirtualCamError(tr(
                "No v4l2loopback device found. Run: sudo modprobe v4l2loopback exclusive_caps=1 card_label=\"Ghosted Camera\""
            ))
        path, name = next((d for d in devs if d[1] == DEVICE_NAME), devs[0])
        self.device_name = name
        self.w, self.h = width, height
        self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
        pix = struct.pack(
            "IIIIIIII", width, height, V4L2_PIX_FMT_YUYV, V4L2_FIELD_NONE, width * 2, width * height * 2, V4L2_COLORSPACE_SRGB, 0
        )
        fmt = struct.pack("I", V4L2_BUF_TYPE_VIDEO_OUTPUT) + b"\0" * (8 - 4 if FORMAT_SIZE == 208 else 0) + pix
        fmt = fmt.ljust(FORMAT_SIZE, b"\0")
        try:
            fcntl.ioctl(self.fd, VIDIOC_S_FMT, bytearray(fmt))
        except OSError as e:
            os.close(self.fd)
            raise VirtualCamError(f"VIDIOC_S_FMT: {e}") from e
        self.out = np.empty((height, width, 2), np.uint8)

    def send(self, frame: np.ndarray) -> None:
        yuv = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV)
        self.out[..., 0] = yuv[..., 0]
        u = yuv[:, 0::2, 1].astype(np.uint16) + yuv[:, 1::2, 1]
        v = yuv[:, 0::2, 2].astype(np.uint16) + yuv[:, 1::2, 2]
        self.out[:, 0::2, 1] = u >> 1  # Y0 U Y1 V
        self.out[:, 1::2, 1] = v >> 1
        try:
            os.write(self.fd, self.out.tobytes())
        except BlockingIOError:
            pass

    def close(self) -> None:
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1
