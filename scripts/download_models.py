"""Download the models Ghosted needs into ./models (person segmentation + offline speech recognition)."""
from __future__ import annotations

import io
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"

SEGMENTER = (
    "selfie_segmenter.tflite",
    "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite",
)
VOSK = [
    ("vosk-model-small-en-us-0.15", "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"),
    ("vosk-model-small-es-0.42", "https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip"),
]


def fetch(url: str) -> bytes:
    print(f"  downloading {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "ghosted-setup"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main() -> int:
    MODELS.mkdir(exist_ok=True)
    name, url = SEGMENTER
    if not (MODELS / name).exists():
        (MODELS / name).write_bytes(fetch(url))
    for name, url in VOSK:
        if (MODELS / name).is_dir():
            continue
        with zipfile.ZipFile(io.BytesIO(fetch(url))) as z:
            z.extractall(MODELS)
    print("Models ready in", MODELS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
