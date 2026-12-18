#!/usr/bin/env bash
# Development setup on Linux/macOS: creates the virtual environment and downloads the models.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3.10}
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/download_models.py
echo "Done. Start the app with: .venv/bin/python main.py"
