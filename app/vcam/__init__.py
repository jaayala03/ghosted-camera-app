"""Virtual camera output, written from scratch (MIT) so the app does not depend on GPL code.

Backends:
- Windows: "Ghosted Camera" (the MIT Unity Capture DirectShow filter, registered by the installer)
  or, as a fallback, the OBS Virtual Camera if OBS Studio is installed.
- Linux: a v4l2loopback device.
- macOS: not available yet.
"""
from __future__ import annotations

import sys

import numpy as np

from ..i18n import register, tr

register({
    "No virtual camera driver found. Reinstall Ghosted or install OBS Studio.":
        "No se encontró el controlador de cámara virtual. Reinstala Ghosted o instala OBS Studio.",
    "No v4l2loopback device found. Run: sudo modprobe v4l2loopback exclusive_caps=1 card_label=\"Ghosted Camera\"":
        "No hay dispositivo v4l2loopback. Ejecuta: sudo modprobe v4l2loopback exclusive_caps=1 card_label=\"Ghosted Camera\"",
    "The virtual camera is not available on macOS yet.": "La cámara virtual aún no está disponible en macOS.",
    "The OBS Virtual Camera is already in use (is OBS running its virtual camera?).":
        "La cámara virtual de OBS ya está en uso (¿OBS tiene su cámara virtual encendida?).",
})

DEVICE_NAME = "Ghosted Camera"


class VirtualCamError(RuntimeError):
    pass


class Output:
    """Common interface: send() takes a BGR uint8 frame of the size given at creation."""

    device_name = DEVICE_NAME
    # Whether we can tell if a call is using the camera (only the Windows "Ghosted Camera").
    knows_receiver = False

    @property
    def connected(self) -> bool:
        """An app has (or had, until refresh()) the virtual camera open."""
        return False

    def refresh(self) -> bool:
        """Checks again whether an app still has the virtual camera open."""
        return self.connected

    def send(self, frame: np.ndarray) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass


def open_output(width: int, height: int, fps: int) -> Output:
    if sys.platform == "win32":
        from . import windows

        return windows.open_output(width, height, fps)
    if sys.platform.startswith("linux"):
        from .linux import V4L2Output

        return V4L2Output(width, height, fps)
    raise VirtualCamError(tr("The virtual camera is not available on macOS yet."))


def call_waiting() -> bool:
    """True if an app has "Ghosted Camera" open while we are not sending (Windows only)."""
    if sys.platform == "win32":
        from . import windows

        return windows.receiver_open()
    return False


def detects_calls() -> bool:
    """Whether call_waiting() works with the virtual camera in use."""
    if sys.platform == "win32":
        from . import windows

        return windows.device_name() in windows.UNITY_NAMES
    return False


def device_name() -> str:
    """Name the user must pick in the video call (for the hint in the UI)."""
    if sys.platform == "win32":
        from . import windows

        return windows.device_name()
    return DEVICE_NAME
