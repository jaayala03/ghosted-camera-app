"""Effect sounds, synthesized with numpy (no audio files), and the bridge that sends them to the call.

- Player: plays them on your speakers. The call doesn't hear them.
- CallBridge: your microphone + the sounds → a virtual audio cable that is already installed (VB-CABLE,
  VoiceMeeter, BlackHole…). In the call you choose that cable as the microphone.

The pranks that must look real (internet dropped, security loop…) are silent on purpose.
"""
from __future__ import annotations

import sys
import threading
from collections import deque

import numpy as np

SR = 48000
SILENT = {"lag", "awkward", "loop", "camoff"}


# ====================================================================== synthesis
class _Pad:
    """Buffer where each effect adds its layers. Times go from 0 to 1 of the effect's length."""

    def __init__(self, seconds: float) -> None:
        self.sec = seconds
        self.n = int(seconds * SR)
        self.out = np.zeros(self.n + SR // 2, np.float32)  # half a second of tail
        self.rng = np.random.default_rng(11)

    def add(self, at: float, sig: np.ndarray, gain: float = 1.0) -> None:
        i = int(at * self.n)
        sig = sig[: len(self.out) - i]
        self.out[i : i + len(sig)] += sig * gain

    def tone(self, f0: float, f1: float, sec: float, shape: str = "sine", vib: float = 0.0, rate: float = 6.0) -> np.ndarray:
        n = int(sec * SR)
        t = np.arange(n) / SR
        f = f0 * (f1 / f0) ** (np.arange(n) / max(1, n)) * (1 + vib * np.sin(2 * np.pi * rate * t))
        ph = 2 * np.pi * np.cumsum(f) / SR
        s = np.sin(ph)
        if shape == "square":
            s = np.tanh(6 * s) * 0.6
        elif shape == "saw":
            s = sum(np.sin(k * ph) / k for k in range(1, 6)) * 0.6
        return (s * self.fade(n)).astype(np.float32)

    def noise(self, sec: float, lo: float, hi: float) -> np.ndarray:
        n = int(sec * SR)
        spec = np.fft.rfft(self.rng.normal(0, 1, n))
        f = np.fft.rfftfreq(n, 1 / SR)
        spec *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
        s = np.fft.irfft(spec, n)
        return (s / (np.abs(s).max() + 1e-6) * self.fade(n)).astype(np.float32)

    @staticmethod
    def fade(n: int, sec: float = 0.006) -> np.ndarray:
        k = min(n // 2, int(sec * SR))
        e = np.ones(n)
        if k:
            e[:k] = np.linspace(0, 1, k)
            e[-k:] = np.linspace(1, 0, k)
        return e

    @staticmethod
    def decay(sig: np.ndarray, sec: float) -> np.ndarray:
        return sig * np.exp(-np.arange(len(sig)) / (sec * SR)).astype(np.float32)

    @staticmethod
    def swell(sig: np.ndarray, peak: float = 0.7) -> np.ndarray:
        x = np.linspace(0, 1, len(sig))
        return (sig * np.where(x < peak, (x / peak) ** 1.5, ((1 - x) / (1 - peak)) ** 1.2)).astype(np.float32)

    # ------------------------------------------------------------------ building blocks
    def boom(self, at: float, gain: float = 1.0) -> None:
        self.add(at, self.decay(self.tone(120, 38, 0.6), 0.16), gain)
        self.add(at, self.decay(self.noise(0.35, 60, 1800), 0.07), gain * 0.7)

    def whoosh(self, at: float, sec: float, lo: float = 300, hi: float = 5000, gain: float = 0.6) -> None:
        self.add(at, self.swell(self.noise(sec, lo, hi), 0.6), gain)

    def pop(self, at: float, f: float = 420, gain: float = 0.7) -> None:
        self.add(at, self.decay(self.tone(f, f * 2.2, 0.09), 0.03), gain)

    def grains(self, t0: float, t1: float, count: int, f0: float, f1: float, sec: float, gain: float, shape: str = "sine") -> None:
        for _ in range(count):
            f = f0 * (f1 / f0) ** self.rng.random()
            self.add(t0 + (t1 - t0) * self.rng.random(), self.decay(self.tone(f, f * 0.98, sec, shape), sec / 4), gain * self.rng.uniform(0.4, 1))

    def crackle(self, t0: float, t1: float, count: int, gain: float, lo: float = 900, hi: float = 9000) -> None:
        for _ in range(count):
            sec = self.rng.uniform(0.004, 0.02)
            self.add(t0 + (t1 - t0) * self.rng.random(), self.decay(self.noise(sec, lo, hi), sec / 3), gain * self.rng.uniform(0.3, 1))

    def glass(self, at: float, gain: float = 0.7) -> None:
        self.add(at, self.decay(self.noise(0.5, 2500, 12000), 0.09), gain)
        for _ in range(16):
            f = self.rng.uniform(2200, 7500)
            self.add(at + self.rng.random() * 0.12, self.decay(self.tone(f, f, 0.3), 0.06), gain * 0.18)


def _matrix(p):
    p.grains(0.0, 0.95, int(26 * p.sec), 500, 2400, 0.07, 0.35, "square")
    p.add(0, p.swell(p.tone(70, 50, p.sec, "saw"), 0.4), 0.35)
    p.whoosh(0.35, p.sec * 0.6, 400, 6000, 0.3)


def _portal(p):
    n = p.noise(p.sec, 150, 2500)
    wob = 0.55 + 0.45 * np.sin(2 * np.pi * np.cumsum(np.linspace(3, 16, len(n))) / SR)
    p.add(0, p.swell(n * wob.astype(np.float32), 0.75), 0.7)
    p.add(0, p.swell(p.tone(70, 420, p.sec, "saw", 0.03), 0.8), 0.3)
    p.boom(0.93, 0.6)


def _dust(p):
    p.whoosh(0, p.sec, 500, 4500, 0.4)
    p.grains(0.05, 1.0, int(24 * p.sec), 1500, 6000, 0.25, 0.22)


def _beam(p):
    for f in (440, 660, 880, 1320):
        p.add(0, p.swell(p.tone(f, f * 1.5, p.sec, vib=0.012, rate=11), 0.6), 0.18)
    p.grains(0.1, 1.0, int(20 * p.sec), 2500, 7000, 0.12, 0.15)


def _smoke(p):
    p.boom(0.02)
    p.add(0.02, p.decay(p.noise(p.sec, 200, 3500), p.sec * 0.28), 0.6)


def _glitch(p):
    for i in range(int(16 * p.sec)):
        sec = p.rng.uniform(0.02, 0.09)
        sig = p.noise(sec, 200, 9000) if i % 2 else p.tone(p.rng.uniform(80, 1800), 200, sec, "square")
        p.add(p.rng.random() * 0.95, sig, 0.4)


def _milk(p):
    p.add(0, p.tone(1400, 260, p.sec * 0.75, vib=0.02), 0.45)
    p.pop(0.8, 300, 1.0)


def _bag(p):
    p.boom(0.02, 0.6)
    p.crackle(0.1, 0.9, int(60 * p.sec), 0.4, 1200, 7000)


def _gameover(p):
    for i, f in enumerate((660, 622, 587, 554, 440, 330, 220)):
        p.add(i * 0.125, p.decay(p.tone(f, f, 0.32, "square"), 0.12), 0.5)


def _blocks(p):
    for i in range(8):
        f = 330 * 2 ** (i / 6)
        p.add(0.08 + i * 0.1, p.decay(p.tone(f, f, 0.16, "square"), 0.05), 0.4)
        p.add(0.08 + i * 0.1, p.decay(p.noise(0.1, 200, 2500), 0.03), 0.3)
    p.add(0.9, p.decay(p.tone(880, 1760, 0.35, "square"), 0.12), 0.4)


def _eliminated(p):
    p.boom(0.05)
    p.glass(0.08)
    p.add(0.35, p.decay(p.tone(220, 110, p.sec * 0.5, "saw"), 0.3), 0.4)


def _blockbreak(p):
    for t in (0.05, 0.22, 0.38, 0.52):
        p.add(t, p.decay(p.noise(0.16, 80, 1400), 0.04), 0.7)
    p.boom(0.62, 0.8)
    p.crackle(0.62, 0.95, 50, 0.5, 200, 2500)


def _ufo(p):
    p.add(0, p.swell(p.tone(300, 900, p.sec, vib=0.09, rate=7), 0.7), 0.5)
    p.add(0, p.swell(p.tone(90, 70, p.sec, "saw", 0.02, 9), 0.4), 0.35)
    p.whoosh(0.82, 0.5, 600, 7000, 0.6)


def _flash(p):
    p.add(0, p.tone(500, 4500, p.sec * 0.22, "saw"), 0.3)
    p.boom(0.22, 0.7)
    p.add(0.22, p.decay(p.tone(3200, 3100, p.sec * 0.8), 0.3), 0.25)


def _cloak(p):
    for f in (900, 1130, 1500):
        p.add(0, p.swell(p.tone(f, f * 0.25, p.sec, vib=0.02, rate=14), 0.25), 0.22)
    p.whoosh(0, p.sec, 200, 1800, 0.35)


def _timetrail(p):
    p.crackle(0, 0.5, int(90 * p.sec), 0.5, 1500, 11000)
    p.add(0, p.swell(p.tone(110, 700, p.sec * 0.55, "saw"), 0.95), 0.4)
    p.boom(0.55, 0.9)
    p.whoosh(0.55, p.sec * 0.45, 200, 6000, 0.7)


def _burn(p):
    p.add(0, p.swell(p.noise(p.sec, 80, 700), 0.5), 0.45)
    p.crackle(0, 1.0, int(70 * p.sec), 0.6)


def _freeze(p):
    p.crackle(0, 0.65, int(45 * p.sec), 0.35, 3000, 12000)
    p.add(0, p.swell(p.tone(500, 1500, p.sec * 0.65, vib=0.01, rate=17), 0.9), 0.14)
    p.glass(0.7, 0.9)


def _cartoon(p):
    p.add(0, p.tone(180, 520, p.sec * 0.35, vib=0.2, rate=14), 0.5)
    p.whoosh(0.4, p.sec * 0.5, 500, 6000, 0.8)
    p.add(0.4, p.swell(p.tone(500, 2600, p.sec * 0.4), 0.3), 0.3)


def _vhs(p):
    t = np.arange(p.n) / SR
    chop = (np.sin(2 * np.pi * 13 * t) > -0.2).astype(np.float32)
    p.add(0, p.tone(700, 2600, p.sec, "saw", 0.12, 9)[: p.n] * chop[: p.n], 0.35)
    p.add(0, p.noise(p.sec, 800, 7000), 0.2)


def _clones(p):
    for i, f in enumerate((380, 480, 600)):
        p.pop(0.12 + i * 0.12, f, 0.9)
        p.whoosh(0.6 + i * 0.08, p.sec * 0.25, 500, 5000, 0.4)


def _tiny(p):
    p.add(0, p.tone(350, 1900, p.sec * 0.35), 0.4)
    for i in range(5):
        p.pop(0.62 + i * 0.075, 900 + 90 * i, 0.5)


RECIPES = {
    "matrix": _matrix, "portal": _portal, "dust": _dust, "beam": _beam, "smoke": _smoke, "glitch": _glitch, "milk": _milk,
    "bag": _bag, "gameover": _gameover, "blocks": _blocks, "eliminated": _eliminated, "blockbreak": _blockbreak, "ufo": _ufo,
    "flash": _flash, "cloak": _cloak, "timetrail": _timetrail, "burn": _burn, "freeze": _freeze, "cartoon": _cartoon,
    "vhs": _vhs, "clones": _clones, "tiny": _tiny,
}
_CACHE: dict[tuple[str, str, float], np.ndarray] = {}


def synth(key: str, mode: str, seconds: float) -> np.ndarray | None:
    """Mono float32 at SR, or None for the silent pranks. mode "in" (coming back) is the same sound reversed."""
    if key not in RECIPES:
        return None
    k = (key, mode, round(seconds, 1))
    if k not in _CACHE:
        pad = _Pad(max(0.5, seconds))
        RECIPES[key](pad)
        s = pad.out
        s = np.tanh(s / (np.abs(s).max() + 1e-6) * 1.4)
        if mode == "in":
            s = s[: pad.n][::-1]
        s = s * pad.fade(len(s), 0.02)
        if len(_CACHE) > 24:
            _CACHE.clear()
        _CACHE[k] = (0.8 * s / (np.abs(s).max() + 1e-6)).astype(np.float32)
    return _CACHE[k]


# ====================================================================== output
class Mixer:
    """Sounds being played, mixed block by block from an audio callback."""

    def __init__(self) -> None:
        self._voices: list[list] = []  # [samples, position]
        self._lock = threading.Lock()

    def add(self, samples: np.ndarray, replace: bool = True) -> None:
        with self._lock:
            if replace:
                self._voices.clear()
            self._voices.append([samples, 0])

    @property
    def idle(self) -> bool:
        return not self._voices

    def read(self, n: int) -> np.ndarray:
        out = np.zeros(n, np.float32)
        with self._lock:
            for v in self._voices:
                part = v[0][v[1] : v[1] + n]
                out[: len(part)] += part
                v[1] += n
            self._voices = [v for v in self._voices if v[1] < len(v[0])]
        return out


class Player:
    """Plays on the default speakers. The stream is open only while something sounds."""

    def __init__(self) -> None:
        self.mixer = Mixer()
        self._stream = None

    def play(self, samples: np.ndarray) -> None:
        import sounddevice as sd

        self.mixer.add(samples)
        if self._stream is not None and self._stream.active:
            return
        self.close()

        def cb(out, n, _t, _s) -> None:
            out[:] = self.mixer.read(n)[:, None]
            if self.mixer.idle:
                raise sd.CallbackStop

        self._stream = sd.OutputStream(samplerate=SR, channels=2, dtype="float32", callback=cb)
        self._stream.start()

    def close(self) -> None:
        if self._stream is not None:
            self._stream.close()
            self._stream = None


CABLES = ("cable input", "cable-a input", "cable-b input", "vb-audio", "voicemeeter input", "voicemeeter aux", "virtual audio cable",
          "blackhole", "ghosted mic")


def find_cables() -> list[tuple[int, str]]:
    """Virtual audio cables installed (outputs whose sound appears as a microphone in other apps)."""
    import sounddevice as sd

    try:
        api = sd.default.hostapi
        if api < 0:
            api = 0
        return [(i, d["name"]) for i, d in enumerate(sd.query_devices())
                if d["max_output_channels"] > 0 and d["hostapi"] == api and any(c in d["name"].lower() for c in CABLES)]
    except Exception:  # noqa: BLE001
        return []


class CallBridge:
    """Microphone + effect sounds → virtual cable."""

    TARGET = int(0.06 * SR)  # audio kept waiting to absorb jitter
    LIMIT = int(0.25 * SR)

    def __init__(self, mic_index: int, out_index: int, gain: float = 0.6) -> None:
        self.mic_index, self.out_index = mic_index, out_index
        self.gain = gain
        self.mixer = Mixer()
        self._buf: deque[np.ndarray] = deque()
        self._have = 0
        self._ready = False  # waits for TARGET samples before (re)starting
        self._lock = threading.Lock()
        self._streams: list = []

    def start(self) -> None:
        """Raises an exception if a device can't be opened."""
        import sounddevice as sd

        try:
            for cls, dev, ch, cb in (
                (sd.OutputStream, self.out_index, 2, lambda out, n, _t, _s: out.__setitem__(slice(None), self.pull(n)[:, None])),
                (sd.InputStream, None if self.mic_index < 0 else self.mic_index, 1, lambda d, _n, _t, _s: self.feed(d[:, 0])),
            ):
                s = cls(samplerate=SR, device=dev, channels=ch, dtype="float32", latency="low", callback=cb)
                self._streams.append(s)
                s.start()
        except Exception:
            self.stop()
            raise

    def feed(self, mic: np.ndarray) -> None:
        with self._lock:
            self._buf.append(np.array(mic, np.float32))
            self._have += len(mic)
            while self._have > self.LIMIT:  # the two devices' clocks drift apart: drop the oldest audio
                self._have -= len(self._buf.popleft())

    def pull(self, n: int) -> np.ndarray:
        out = np.zeros(n, np.float32)
        with self._lock:
            if not self._ready:
                self._ready = self._have >= max(self.TARGET, n)
            if self._ready:
                i = 0
                while i < n and self._buf:
                    b = self._buf[0]
                    k = min(n - i, len(b))
                    out[i : i + k] = b[:k]
                    i += k
                    self._have -= k
                    if k == len(b):
                        self._buf.popleft()
                    else:
                        self._buf[0] = b[k:]
                self._ready = i == n
        return np.clip(out + self.gain * self.mixer.read(n), -1.0, 1.0)

    def stop(self) -> None:
        for s in self._streams:
            try:
                s.close()
            except Exception:  # noqa: BLE001
                pass
        self._streams = []


CABLE_URL = "https://vb-audio.com/Cable/" if sys.platform != "linux" else "https://docs.pipewire.org/page_module_loopback.html"
