"""Persistent settings and file locations.

- Resources (models, assets) live next to the code, or inside the PyInstaller bundle.
- User data (settings, captured background) lives in the per-user app data folder, so the
  app also works when installed in a read-only location such as Program Files.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_ID = "Ghosted"
ROOT = Path(__file__).resolve().parent.parent
RES_DIR = Path(getattr(sys, "_MEIPASS", ROOT))  # bundled resources (PyInstaller) or the project
MODELS_DIR = RES_DIR / "models"
ASSETS_DIR = RES_DIR / "assets"


def _data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        d = base / APP_ID
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Application Support" / APP_ID
    else:
        d = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / APP_ID.lower()
    d.mkdir(parents=True, exist_ok=True)
    return d


DATA_DIR = _data_dir()
CONFIG_PATH = DATA_DIR / "config.json"
BACKGROUND_PATH = DATA_DIR / "background.png"

# Migration from development versions, which stored everything next to the project.
for _name in ("config.json", "background.png", "background.json"):
    _old, _new = ROOT / _name, DATA_DIR / _name
    if _old.exists() and not _new.exists():
        try:
            shutil.copy2(_old, _new)
        except OSError:
            pass

SEG_MODEL = MODELS_DIR / "selfie_segmenter.tflite"
VOSK_MODELS = {
    "en": MODELS_DIR / "vosk-model-small-en-us-0.15",
    "es": MODELS_DIR / "vosk-model-small-es-0.42",
}

DEFAULT_PHRASES = {
    "en": {
        "exit": ["see you", "see you later", "goodbye", "i'm out"],
        "return": ["i'm back", "back again", "here i am"],
    },
    "es": {
        "exit": ["nos vemos", "hasta luego", "me despido"],
        "return": ["ya volví", "estoy de vuelta", "aquí estoy"],
    },
}


def _default_phrases() -> dict:
    return json.loads(json.dumps(DEFAULT_PHRASES))


@dataclass
class Config:
    language: str = ""  # "" = system language; "en" | "es"
    voice_language: str = ""  # "" = same as the UI
    camera_name: str = ""
    mic_index: int = -1  # -1 = system default microphone
    width: int = 1920  # capture resolution (the output is always 1280x720)
    height: int = 1080
    fps: int = 30
    auto_frame: bool = True
    zoom_max: float = 1.6
    auto_light: bool = True
    fill_light: bool = True
    sharpen: bool = True
    bg_mode: str = "real"
    bg_image_path: str = ""
    blur_strength: float = 6.0
    mirror: bool = False
    virtual_cam: bool = True
    voice_enabled: bool = True
    phrases: dict = field(default_factory=_default_phrases)  # language → {"exit": [...], "return": [...]}
    effect_seconds: float = 3.0
    effect_key: str = "matrix"  # or "random"
    return_seconds: float = 2.5
    hotkey_exit: str = "ctrl+alt+v"
    hotkey_return: str = "ctrl+alt+r"
    check_updates: bool = True  # look for a new release on GitHub at startup
    skip_version: str = ""  # a release the user chose to skip
    onboarded: bool = False  # the setup guide has been shown
    close_action: str = ""  # closing the window: "" = ask | "tray" | "quit"
    clip_format: str = "mp4"  # or "gif"
    clip_watermark: bool = True
    clip_dir: str = ""  # "" = the user's Videos folder
    favorites: list = field(default_factory=list)  # [{"effect": key, "phrase": "...", "hotkey": "Ctrl+Alt+1"}]
    gesture_exit: str = ""  # "" = off | "palm" | "cover"
    gesture_return: str = ""
    auto_return: int = 0  # seconds away before coming back by itself (0 = never)
    sounds: bool = False
    sound_volume: int = 60  # %
    call_audio: str = ""  # name of the virtual cable that gets microphone + sounds ("" = off)

    @classmethod
    def load(cls) -> "Config":
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                # Older versions: loose phrases in Spanish.
                if "phrases" not in data and ("exit_phrases" in data or "return_phrases" in data):
                    ph = _default_phrases()
                    ph["es"]["exit"] = data.get("exit_phrases") or ph["es"]["exit"]
                    ph["es"]["return"] = data.get("return_phrases") or ph["es"]["return"]
                    data["phrases"] = ph
                data.setdefault("onboarded", True)  # updating from a version without the guide
                known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
                cfg = cls(**known)
                for lang, ph in DEFAULT_PHRASES.items():  # new languages
                    cfg.phrases.setdefault(lang, json.loads(json.dumps(ph)))
                return cfg
            except Exception:  # noqa: BLE001
                pass
        return cls()

    def save(self) -> None:
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")

    # Shortcuts for the active voice language.
    def voice_lang(self, ui_lang: str) -> str:
        return self.voice_language if self.voice_language in VOSK_MODELS else ui_lang

    def phrases_for(self, lang: str, kind: str) -> list[str]:
        return list(self.phrases.get(lang, DEFAULT_PHRASES.get(lang, DEFAULT_PHRASES["en"]))[kind])

    def set_phrases(self, lang: str, kind: str, items: list[str]) -> None:
        self.phrases.setdefault(lang, {"exit": [], "return": []})[kind] = list(items)
