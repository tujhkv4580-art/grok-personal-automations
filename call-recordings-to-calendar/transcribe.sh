#!/usr/bin/env bash
# Transcribe a phone-call recording to Hebrew text.
# Usage: transcribe.sh <audio-file>
# Prints the transcript to stdout and writes <audio-file>.txt next to the input
# (same basename, .txt suffix). Accepts m4a, amr, mp3, 3gp, ogg, wav, and anything ffmpeg can decode.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
VENV="${WHISPER_VENV:-$ROOT/venv}"
PY="$ROOT/transcribe.py"

usage() {
  echo "Usage: $0 <audio-file>" >&2
  exit 2
}

[[ $# -eq 1 ]] || usage
[[ -n "${1:-}" ]] || usage

input=$1
if [[ ! -e "$input" ]]; then
  echo "error: file not found: $input" >&2
  exit 1
fi
if [[ ! -f "$input" ]]; then
  echo "error: not a regular file: $input" >&2
  exit 1
fi
if [[ ! -s "$input" ]]; then
  echo "error: file is empty: $input" >&2
  exit 1
fi

PYTHON="${WHISPER_PYTHON:-}"
if [[ -z "$PYTHON" && -x "$VENV/bin/python" ]]; then
  PYTHON="$VENV/bin/python"
fi
if [[ -z "$PYTHON" ]]; then
  PYTHON="$(command -v python3 || true)"
fi
if [[ -z "$PYTHON" ]]; then
  echo "error: no Python interpreter found (set WHISPER_PYTHON or create $VENV)" >&2
  exit 1
fi
if [[ ! -f "$PY" ]]; then
  echo "error: missing $PY" >&2
  exit 1
fi
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "error: ffmpeg not found" >&2
  exit 1
fi

# Resolve to an absolute path so the .txt lands next to the real file
if command -v realpath >/dev/null 2>&1; then
  input=$(realpath -- "$input")
else
  input=$(readlink -f -- "$input")
fi

tmpdir=$(mktemp -d -t call-transcribe.XXXXXX)
cleanup() { rm -rf -- "$tmpdir"; }
trap cleanup EXIT

wav="$tmpdir/audio.wav"

# 16 kHz mono PCM16 — Whisper's expected format. Quiet, no stdin (cron-safe).
if ! ffmpeg -hide_banner -loglevel error -nostdin -y \
    -i "$input" -ac 1 -ar 16000 -c:a pcm_s16le -f wav "$wav"
then
  echo "error: ffmpeg failed to decode: $input" >&2
  exit 1
fi

if [[ ! -s "$wav" ]]; then
  echo "error: ffmpeg produced an empty wav from: $input" >&2
  exit 1
fi

export HF_HOME="${HF_HOME:-$ROOT/models}"
export HUGGINGFACE_HUB_CACHE="${HUGGINGFACE_HUB_CACHE:-$HF_HOME/hub}"
export HF_HUB_DISABLE_PROGRESS_BARS=1
export HF_HUB_DISABLE_TELEMETRY=1
export TOKENIZERS_PARALLELISM=false
# Avoid OpenMP oversubscription with ctranslate2's own threads
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export WHISPER_MODEL_PATH="${WHISPER_MODEL_PATH:-$ROOT/models/whisper-he}"

exec "$PYTHON" "$PY" "$wav" "$input"
