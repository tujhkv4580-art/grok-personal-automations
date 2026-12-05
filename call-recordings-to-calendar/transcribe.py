#!/usr/bin/env python3
"""Transcribe a 16 kHz mono WAV to Hebrew text. Called by transcribe.sh."""
from __future__ import annotations

import logging
import os
import sys
import wave
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HOME", str(SCRIPT_DIR / "models"))
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# int8 is ~2 GB but mixes English fragments into Hebrew on this model.
# int16 is ~3.4 GB and matches float32 quality. float32 is ~7 GB.
MODEL_PATH = os.environ.get(
    "WHISPER_MODEL_PATH", str(SCRIPT_DIR / "models" / "whisper-he")
)
COMPUTE_TYPE = os.environ.get("WHISPER_COMPUTE_TYPE", "int16")
LANGUAGE = "he"
SAMPLE_RATE = 16000


def load_wav_mono_16k(path: Path):
    """Load a PCM16 mono 16 kHz WAV as float32 in [-1, 1]. Avoids PyAV."""
    import numpy as np

    with wave.open(str(path), "rb") as wf:
        channels = wf.getnchannels()
        rate = wf.getframerate()
        width = wf.getsampwidth()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if channels != 1 or rate != SAMPLE_RATE or width != 2:
        print(
            f"error: expected 16 kHz mono PCM16 wav, got "
            f"{rate} Hz, {channels} ch, {width * 8}-bit: {path}",
            file=sys.stderr,
        )
        raise SystemExit(1)

    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: transcribe.py <wav> <original-audio>", file=sys.stderr)
        return 2

    wav = Path(sys.argv[1])
    original = Path(sys.argv[2])
    if not wav.is_file():
        print(f"error: wav not found: {wav}", file=sys.stderr)
        return 1

    logging.getLogger("faster_whisper").setLevel(logging.ERROR)
    logging.getLogger("faster_whisper.transcribe").setLevel(logging.ERROR)

    from faster_whisper import WhisperModel

    audio = load_wav_mono_16k(wav)
    if audio.size == 0:
        print(f"error: wav has no samples: {wav}", file=sys.stderr)
        return 1

    threads = os.cpu_count() or 4
    model = WhisperModel(
        MODEL_PATH,
        device="cpu",
        compute_type=COMPUTE_TYPE,
        cpu_threads=threads,
        local_files_only=True,
    )

    segments, _info = model.transcribe(
        audio,
        language=LANGUAGE,
        beam_size=5,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=500),
        # Previous-text conditioning caused repetition loops on this model.
        condition_on_previous_text=False,
        without_timestamps=False,
    )

    parts = []
    for seg in segments:
        text = (seg.text or "").strip()
        if text:
            parts.append(text)
    transcript = "\n".join(parts).strip()
    transcript_out = (transcript + "\n") if transcript else ""

    out_txt = original.with_suffix(".txt")
    try:
        out_txt.write_text(transcript_out, encoding="utf-8")
    except OSError as exc:
        print(f"error: could not write {out_txt}: {exc}", file=sys.stderr)
        sys.stdout.write(transcript_out)
        sys.stdout.flush()
        return 1

    sys.stdout.write(transcript_out)
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
