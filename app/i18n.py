"""Translations (English source strings → Spanish).

Usage: ``tr("Reconnecting…")``. The language defaults to the system one (Spanish if the
system locale is Spanish, English otherwise) and can be changed with ``set_language``.
"""
from __future__ import annotations

import locale

SUPPORTED = {"en": "English", "es": "Español"}
_lang = "en"

ES: dict[str, str] = {}


def system_language() -> str:
    try:
        from PySide6.QtCore import QLocale

        code = QLocale.system().name()  # e.g. "es_CO"
    except Exception:  # noqa: BLE001
        code = (locale.getlocale()[0] or "") if locale.getlocale() else ""
    return "es" if code.lower().startswith("es") else "en"


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if lang in SUPPORTED else system_language()


def language() -> str:
    return _lang


def tr(text: str) -> str:
    if _lang == "es":
        return ES.get(text, text)
    return text


def register(catalog: dict[str, str]) -> None:
    """Adds Spanish translations (each module can contribute its own)."""
    ES.update(catalog)
