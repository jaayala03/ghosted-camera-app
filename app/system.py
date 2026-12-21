"""Integration with the desktop: start with the system and a single running instance."""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from .config import DATA_DIR, ROOT

TRAY_ARG = "--tray"  # start hidden in the notification area, with the camera off
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "Ghosted"


# ---------------------------------------------------------------------- start with the system
def _command() -> list[str]:
    if os.environ.get("APPIMAGE"):
        return [os.environ["APPIMAGE"], TRAY_ARG]
    if getattr(sys, "frozen", False):
        return [sys.executable, TRAY_ARG]
    exe = Path(sys.executable)
    windowless = exe.with_name("pythonw.exe")
    return [str(windowless if windowless.exists() else exe), str(ROOT / "main.py"), TRAY_ARG]


def _desktop_file() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / "ghosted.desktop"


def autostart_supported() -> bool:
    return sys.platform == "win32" or sys.platform.startswith("linux")


def autostart_enabled() -> bool:
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                return bool(winreg.QueryValueEx(k, RUN_NAME)[0])
        except OSError:
            return False
    return _desktop_file().exists()


def set_autostart(on: bool) -> None:
    """Raises OSError if the system refuses."""
    if sys.platform == "win32":
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, " ".join(f'"{a}"' if a != TRAY_ARG else a for a in _command()))
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        return
    f = _desktop_file()
    if on:
        f.parent.mkdir(parents=True, exist_ok=True)
        cmd = " ".join(f'"{a}"' if a != TRAY_ARG else a for a in _command())
        f.write_text(f"[Desktop Entry]\nType=Application\nName=Ghosted\nExec={cmd}\nTerminal=false\n", encoding="utf-8")
    else:
        f.unlink(missing_ok=True)


# ---------------------------------------------------------------------- single instance
class SingleInstance(QObject):
    """Two copies would fight for the webcam: the second one asks the first to show its window."""

    def __init__(self, on_show: Callable[[], None]) -> None:
        super().__init__()
        self._on_show = on_show
        self._name = "ghosted-" + hashlib.sha1(str(DATA_DIR).encode("utf-8")).hexdigest()[:12]
        self._server: QLocalServer | None = None

    def acquire(self) -> bool:
        """False if another copy is running (it has been told to come forward)."""
        sock = QLocalSocket()
        sock.connectToServer(self._name)
        if sock.waitForConnected(400):
            if sys.platform == "win32":
                import ctypes

                ctypes.windll.user32.AllowSetForegroundWindow(-1)
            sock.write(b"show")
            sock.waitForBytesWritten(400)
            sock.disconnectFromServer()
            return False
        QLocalServer.removeServer(self._name)  # left over from a crash (Linux)
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._incoming)
        self._server.listen(self._name)
        return True

    def _incoming(self) -> None:
        while (s := self._server.nextPendingConnection()) is not None:
            s.disconnected.connect(s.deleteLater)
        self._on_show()

    def release(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
