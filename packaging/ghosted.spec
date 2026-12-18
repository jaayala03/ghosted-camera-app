# PyInstaller spec for Ghosted (one-folder build: Qt stays as separate, replaceable libraries).
# Build from the repository root:  pyinstaller packaging/ghosted.spec --noconfirm
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = Path(SPECPATH).parent
WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"

datas = [
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "models"), "models"),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
]
# Face/eye detectors used by the "worst face" prank.
datas += collect_data_files("cv2", includes=["data/haarcascade_frontalface_default.xml", "data/haarcascade_eye.xml"])
datas += collect_data_files("mediapipe", excludes=["**/*.py", "**/testdata/**", "**/examples/**"])
binaries = collect_dynamic_libs("mediapipe") + collect_dynamic_libs("vosk")

hidden = ["vosk", "sounddevice", "mediapipe.tasks.python.vision"]
if WIN:
    hidden += ["pygrabber.dshow_graph", "comtypes.stream", "keyboard"]
elif not MAC:
    hidden += ["keyboard"]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
              "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtPdf", "PySide6.QtCharts", "PySide6.QtDataVisualization",
              "PySide6.QtMultimedia", "PySide6.QtBluetooth", "PySide6.QtNetworkAuth", "PySide6.QtSql", "jax", "torch",
              "tensorflow", "sentencepiece"],
    noarchive=False,  # True breaks PySide6 (shiboken reads module sources through linecache)
)
# Unused heavy libraries: FFmpeg video I/O, software OpenGL, Qt Quick/QML/PDF and Qt translations we don't ship.
DROP = ("opencv_videoio_ffmpeg", "opengl32sw", "Qt6Quick", "Qt6Qml", "Qt6Pdf", "Qt6VirtualKeyboard", "Qt6OpenGL",
        "libQt6Quick", "libQt6Qml", "libQt6Pdf", "libQt6VirtualKeyboard")
a.binaries = [b for b in a.binaries if not any(Path(b[0]).name.startswith(d) for d in DROP)]
a.datas = [d for d in a.datas if not ("translations" in Path(d[0]).parts and "PySide6" in Path(d[0]).parts
                                      and not Path(d[0]).name.startswith(("qtbase_en", "qtbase_es")))]
pyz = PYZ(a.pure)

icon = str(ROOT / "assets" / ("logo.ico" if WIN else "logo.png"))
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Ghosted",
    console=False,
    icon=icon,
    version=str(ROOT / "packaging" / "windows" / "version_info.txt") if WIN else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Ghosted")

if MAC:
    app = BUNDLE(coll, name="Ghosted.app", icon=None, bundle_identifier="co.com.jonathanayala.ghosted",
                 info_plist={"NSCameraUsageDescription": "Ghosted processes your camera to create the video effects.",
                             "NSMicrophoneUsageDescription": "Ghosted listens for your trigger phrases, offline."})
