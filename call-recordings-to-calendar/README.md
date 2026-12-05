# Call recordings to calendar

Local Hebrew transcription of phone-call recordings, plus a Grok Bot routine that turns clear appointments into Google Calendar events.

## Transcription

`transcribe.sh` decodes any audio format ffmpeg supports (m4a, amr, mp3, 3gp, ogg, wav, …) to 16 kHz mono PCM16, then runs `transcribe.py`.

```sh
./transcribe.sh recording.m4a
```

The transcript is printed to stdout and saved next to the input as `recording.txt`.

### Model

- [`ivrit-ai/whisper-large-v3-turbo-ct2`](https://huggingface.co/ivrit-ai/whisper-large-v3-turbo-ct2) via [`faster-whisper`](https://github.com/SYSTRAN/faster-whisper)
- Runs on CPU with **`compute_type=int16`**
- Do **not** use `int8` with this model: it mixes English fragments into the Hebrew output
- Default model path: `./models/whisper-he` (override with `WHISPER_MODEL_PATH`)
- On this hardware, transcription took about 22 seconds per minute of audio, with peak RAM around 3.6 GB

Install ffmpeg, create a virtualenv, then:

```sh
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
# download the CTranslate2 model into ./models/whisper-he
```

`requirements-lock.txt` pins the versions that were tested (`faster-whisper` 1.2.1).

## Grok Bot routine flow

The transcription script is only the local step. The daily flow looks like this:

1. The phone app **FolderSync** copies new call recordings to a Google Drive folder about once an hour.
2. A Grok Bot routine watches that folder for **new files** (files already present when the routine was saved are the baseline and do not trigger it).
3. Each new recording is downloaded and passed to `transcribe.sh`.
4. The bot reads the Hebrew transcript and looks for calendar-relevant information (appointments, callbacks, deadlines).
5. If the date and time are clear, it adds an event to the primary Google Calendar: a short Hebrew title, a description, no attendees. It checks for duplicates first.
6. If the date or time is ambiguous, it asks in chat instead of adding anything.
7. The routine never sends messages on the user's behalf and never deletes the Drive files.
8. It only pings the user when something was added, something is ambiguous, or something failed.

This repository does not include recordings, transcripts, or Drive folder identifiers.

## Privacy

Keep recordings and `.txt` transcripts outside git. The top-level `.gitignore` already ignores `models/` and `venv/`.
