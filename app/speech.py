"""Offline listening (Vosk, English or Spanish) and trigger-phrase detection."""
from __future__ import annotations

import json
import queue
import threading
import time
import unicodedata
from typing import Callable

import numpy as np

from .config import VOSK_MODELS
from .i18n import register, tr

register({
    "Could not load speech recognition: {e}": "No se pudo cargar el reconocimiento de voz: {e}",
    "Could not open the microphone: {e}": "No se pudo abrir el micrófono: {e}",
})


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


class PhraseListener:
    """Thread that listens to the microphone and calls on_trigger('exit'|'return', phrase)."""

    def __init__(
        self,
        mic_index: int,
        exit_phrases: list[str],
        return_phrases: list[str],
        on_trigger: Callable[[str, str], None],
        on_text: Callable[[str], None],
        on_error: Callable[[str], None],
        on_level: Callable[[float], None] | None = None,
        language: str = "en",
    ) -> None:
        self.model_path = VOSK_MODELS.get(language, VOSK_MODELS["en"])
        self.on_level = on_level
        self.mic_index = mic_index
        self.phrases = [("exit", normalize(p)) for p in exit_phrases if p.strip()] + [
            ("return", normalize(p)) for p in return_phrases if p.strip()
        ]
        self.on_trigger = on_trigger
        self.on_text = on_text
        self.on_error = on_error
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._last_fire = 0.0

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _match(self, text: str) -> tuple[str, str] | None:
        t = f" {normalize(text)} "
        for kind, phrase in self.phrases:
            if f" {phrase} " in t:
                return kind, phrase
        return None

    def _run(self) -> None:
        try:
            import sounddevice as sd
            import vosk

            vosk.SetLogLevel(-1)
            model = vosk.Model(str(self.model_path))
        except Exception as e:  # noqa: BLE001
            self.on_error(tr("Could not load speech recognition: {e}").format(e=e))
            return

        rate = 16000
        audio: queue.Queue[bytes] = queue.Queue()

        def cb(indata, frames, t, status):  # noqa: ARG001
            audio.put(bytes(indata))

        try:
            device = None if self.mic_index < 0 else self.mic_index
            stream = sd.RawInputStream(samplerate=rate, blocksize=1600, device=device, dtype="int16", channels=1, callback=cb)
        except Exception as e:  # noqa: BLE001
            self.on_error(tr("Could not open the microphone: {e}").format(e=e))
            return

        rec = vosk.KaldiRecognizer(model, rate)
        with stream:
            while not self._stop.is_set():
                try:
                    data = audio.get(timeout=0.3)
                except queue.Empty:
                    continue
                if self.on_level is not None:
                    pcm = np.frombuffer(data, np.int16).astype(np.float32)
                    rms = float(np.sqrt(np.mean(pcm * pcm))) if len(pcm) else 0.0
                    self.on_level(min(1.0, rms / 6000.0))
                if rec.AcceptWaveform(data):
                    text = json.loads(rec.Result()).get("text", "")
                    final = True
                else:
                    text = json.loads(rec.PartialResult()).get("partial", "")
                    final = False
                if not text:
                    continue
                self.on_text(text if final else text + "…")
                hit = self._match(text)
                if hit and time.monotonic() - self._last_fire > 2.5:
                    self._last_fire = time.monotonic()
                    rec.Reset()  # don't trigger again with the same audio
                    self.on_trigger(*hit)
