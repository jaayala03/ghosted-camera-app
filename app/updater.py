"""In-app updates from the GitHub releases of the project.

- Windows: downloads the new installer and runs it silently over the current installation
  (same AppId, so settings and the virtual camera stay). Windows asks once for admin rights.
- Linux AppImage: downloads the new AppImage and replaces the running file.
- Anything else (running from source, the .tar.gz): opens the release page.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import brand

API_LATEST = "https://api.github.com/repos/jaayala03/ghosted-camera-app/releases/latest"
USER_AGENT = f"Ghosted/{brand.VERSION} (update check)"


@dataclass
class Release:
    version: str
    page_url: str
    asset_url: str | None  # None: this install can't update itself (open the page instead)
    asset_name: str | None
    size: int


def _ver(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) or (0,)


def is_newer(remote: str, local: str = brand.VERSION) -> bool:
    return _ver(remote) > _ver(local)


def can_self_update() -> bool:
    if not getattr(sys, "frozen", False):
        return False
    if sys.platform == "win32":
        return True
    return bool(os.environ.get("APPIMAGE"))


def _asset_suffix() -> str | None:
    if sys.platform == "win32":
        return "-Windows-Setup.exe"
    if os.environ.get("APPIMAGE"):
        return "-Linux-x86_64.AppImage"
    return None


def check(timeout: float = 10.0) -> Release | None:
    """The latest release if it is newer than this version, otherwise None. Raises on network errors."""
    req = urllib.request.Request(API_LATEST, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    version = str(data.get("tag_name", "")).lstrip("v")
    if not version or data.get("draft") or data.get("prerelease") or not is_newer(version):
        return None
    suffix = _asset_suffix() if can_self_update() else None
    asset = next((a for a in data.get("assets", []) if suffix and a.get("name", "").endswith(suffix)), None)
    return Release(
        version=version,
        page_url=data.get("html_url", brand.REPO_URL + "/releases/latest"),
        asset_url=asset.get("browser_download_url") if asset else None,
        asset_name=asset.get("name") if asset else None,
        size=int(asset.get("size", 0)) if asset else 0,
    )


def download(rel: Release, progress: Callable[[float], None] | None = None) -> Path:
    """Downloads the release asset to a temporary folder (next to the AppImage on Linux)."""
    assert rel.asset_url and rel.asset_name
    if sys.platform != "win32" and os.environ.get("APPIMAGE"):
        dest = Path(os.environ["APPIMAGE"]).with_suffix(".new")
    else:
        dest = Path(tempfile.gettempdir()) / rel.asset_name
    req = urllib.request.Request(rel.asset_url, headers={"User-Agent": USER_AGENT})
    tmp = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or rel.size or 0)
        done = 0
        while chunk := r.read(1 << 16):
            f.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(done / total)
    if rel.size and tmp.stat().st_size != rel.size:
        tmp.unlink(missing_ok=True)
        raise OSError("incomplete download")
    tmp.replace(dest)
    return dest


def install(path: Path) -> None:
    """Starts the update. The caller must quit the app right after."""
    if sys.platform == "win32":
        import ctypes

        params = "/SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /RELAUNCH=1"
        # ShellExecute (not CreateProcess) so Windows can show the admin prompt the installer needs.
        r = ctypes.windll.shell32.ShellExecuteW(None, "open", str(path), params, None, 1)
        if r <= 32:
            raise OSError(f"could not start the installer ({r})")
        return
    appimage = os.environ.get("APPIMAGE")
    if appimage:
        os.chmod(path, 0o755)
        os.replace(path, appimage)
        import subprocess

        subprocess.Popen([appimage], start_new_session=True)
        return
    raise OSError("this installation can't update itself")
