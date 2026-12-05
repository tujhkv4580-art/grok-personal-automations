#!/usr/bin/env bash
# Create a venv, install Python deps, and download the Hebrew CTranslate2 model.
# Requires: python3, ffmpeg (ffmpeg is used at transcribe time, not for this download).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 not found" >&2
  exit 1
fi

python3 -m venv venv
# huggingface_hub comes with faster-whisper; install the locked set.
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements-lock.txt

MODEL_DIR="${WHISPER_MODEL_PATH:-$ROOT/models/whisper-he}"
mkdir -p "$MODEL_DIR"
export WHISPER_MODEL_PATH="$MODEL_DIR"

./venv/bin/python - <<'PY'
from huggingface_hub import snapshot_download
import os

dest = os.environ["WHISPER_MODEL_PATH"]
print("Downloading ivrit-ai/whisper-large-v3-turbo-ct2 to", dest)
snapshot_download("ivrit-ai/whisper-large-v3-turbo-ct2", local_dir=dest)
print("Model ready at", dest)
PY

echo
echo "Done. Try: $ROOT/transcribe.sh /path/to/recording.m4a"
echo "Use compute_type=int16 (the default). Do not use int8 with this model."
