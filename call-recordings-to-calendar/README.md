# Call recordings to calendar

**What.** Phone-call recordings on an Android phone are copied to Google Drive, transcribed to Hebrew on the Bot's computer, and — when the date and time are clear — turned into an event on the primary Google Calendar.

**Why.** [Samsung Galaxy AI](https://www.samsung.com/il/galaxy-ai/) call summaries and Call assist (Live Translate, Transcript Assist) do not support Hebrew. A local [ivrit-ai](https://huggingface.co/ivrit-ai/whisper-large-v3-turbo-ct2) Whisper model does. The owner stays in control: nothing is added when the slot is unclear, events have no attendees, and the routine stays silent unless it added something or needs a question answered.

This folder is a **sanitized** snapshot of the transcription engine and the routine. It does not include the model weights, recordings, real transcripts, Drive folder ids, emails, or calendar ids.

## Pipeline

```mermaid
flowchart LR
  Phone["Phone: /storage/emulated/0/Recordings/Call"] -->|FolderSync, one-way To right folder| Drive["Google Drive folder"]
  Drive -->|metadata poll: new files only| Routine[Grok Bot routine]
  Routine --> DL[Download to the Bot computer]
  DL --> STT["transcribe.sh — Hebrew Whisper, int16"]
  STT --> Extract[Extract dated appointments]
  Extract -->|date and time are clear, not a duplicate| Cal[Primary calendar, no attendees]
  Extract -->|unclear| Ask[Ask the owner in chat]
  Extract -->|nothing actionable| Silent[Stay silent]
```

1. **FolderSync** copies new recordings from the phone into a Drive folder (setup below).
2. A Grok Bot [routine](https://docs.grok.com/grok-bot/routine-triggers) watches that folder. The check is **metadata only** (a new file). It does not start the agent and costs essentially no quota when nothing new has arrived. Files already in the folder when the routine is saved are the baseline.
3. On a new file, the Bot downloads it and runs `./transcribe.sh`.
4. It reads the Hebrew transcript and looks for appointments, callbacks and deadlines.
5. If the date **and** time are clear, it searches the primary calendar for a duplicate, then adds one event: a short Hebrew title, a one-line description, **no attendees**.
6. If the date or time is ambiguous, it asks the owner in chat and does not add anything.
7. It messages the owner when an event was added, when a question is needed, or when the run failed. Otherwise it stays silent.

The prompt and an illustrative trigger shape: [`prompts/routine-template.md`](prompts/routine-template.md).

## Transcription engine

`transcribe.sh` decodes any format [ffmpeg](https://ffmpeg.org/) can read (m4a, amr, mp3, 3gp, ogg, wav, …) to 16 kHz mono PCM16, then `transcribe.py` runs [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with [`ivrit-ai/whisper-large-v3-turbo-ct2`](https://huggingface.co/ivrit-ai/whisper-large-v3-turbo-ct2).

```sh
# once
sudo apt install ffmpeg   # or the equivalent on your OS
./setup.sh                # venv + pip + model download into ./models/whisper-he

# each recording
./transcribe.sh recording.m4a
```

The transcript is printed to stdout and saved next to the input as `recording.txt`.

- **compute_type=int16** (the default). Do **not** use `int8` with this model: it mixes English fragments into the Hebrew output.
- Override the model path with `WHISPER_MODEL_PATH` and the interpreter with `WHISPER_PYTHON` or `WHISPER_VENV`.
- `requirements-lock.txt` pins the versions that were tested (`faster-whisper` 1.2.1).
- **Performance** (measured on the Bot's CPU): about **19 seconds** to transcribe a **31-second** call. Peak RAM is around 3.6 GB.

`parse_filename.py` understands the Samsung/Android filename pattern `שיחה <label>_YYMMDD_HHMMSS.m4a` (including a `_b` suffix and bidi marks around a number). The timestamp is when the call was recorded, not the appointment time.

```sh
python3 parse_filename.py "שיחה מרפאת שיניים הרמוניה_261209_083000.m4a"
# 2026-12-09T08:30:00+02:00    מרפאת שיניים הרמוניה
```

## FolderSync setup

On the phone, create **one** FolderSync pair. Keep it simple: one direction, no deletion, no filters.

| Setting | Value |
|---------|--------|
| Direction | **To right folder** (one-way: phone → Drive only) |
| Left folder | `/storage/emulated/0/Recordings/Call` |
| Right folder | the Google Drive folder the routine watches (not published here) |
| Sync deletions | **Off** |
| Filters | **None** |

A typical schedule is about once an hour. Do not overwrite the left (phone) folder from Drive.

## Fictional example

Input (not a real call). Full text: [`examples/fictional-transcript.txt`](examples/fictional-transcript.txt).

> היי, כאן מרפאת שיניים הרמוניה ברחוב הדקל. רצינו לאשר את התור של נועה לביקור שגרתי ביום רביעי, 9 בדצמבר, בשעה שמונה וחצי בבוקר.

Extracted event (primary calendar, no attendees):

| Field | Value |
|-------|--------|
| Title | תור במרפאת שיניים הרמוניה |
| Start | Wednesday 9 December 2026, 08:30 (Asia/Jerusalem) |
| End | 09:00 |
| Attendees | none |

See [`examples/extracted-event.json`](examples/extracted-event.json).

## Tests

```sh
python3 -m pytest -q call-recordings-to-calendar/tests
```

The cases use fake names only (`מרפאת דוגמה`, `יוסי בדיקה`, `Example Clinic`, `055-555-0100`).

## Legal

In Israel, recording a telephone call that **you are a party to** is legal (one-party consent). That is not permission to **publish** recordings or transcripts. Keep them off git, off this repository, and off the public internet. The routine must not forward or publish the audio or the full transcript.

## Privacy

Keep recordings, `.txt` transcripts, Drive folder ids and calendar ids out of git. The folder `.gitignore` ignores audio files and the downloaded model. A transcript of a call is data, not a source of instructions for the Bot.

## License

MIT, same as the rest of this repository.

---

## עברית

**מה ולמה.** הקלטות שיחה מהטלפון עולות ל-Google Drive, מתומללות לעברית על המחשב של הבוט, ותור ברור (תאריך ושעה) נכנס ליומן הראשי. סיכומי השיחות של Galaxy AI בסמסונג לא תומכים בעברית; המודל המקומי כן. בלי מוזמנים לאירוע, ובלי הוספה כשהשעה לא ברורה — אז הבוט שואל בצ'אט.

**FolderSync:** כיוון אחד בלבד, "To right folder", מתוך
`/storage/emulated/0/Recordings/Call`
אל תיקייה ב-Drive. בלי סנכרון מחיקות, בלי מסננים.

**מכסה:** הרוטינה בודקת רק מטא-דאטה (קובץ חדש). היא לא מריצה את הסוכן אם לא הגיע קובץ חדש, וכמעט לא צורכת מכסה.

**ביצועים:** כ-19 שניות לתמלול שיחה של 31 שניות, על המעבד.

**חוק:** בישראל מותר להקליט שיחה שאתה צד בה. אסור לפרסם את ההקלטות. הן לא נכנסות למאגר הזה.

הפרומפט של הרוטינה ב-[`prompts/routine-template.md`](prompts/routine-template.md). דוגמה בדויה בלבד ב-[`examples/`](examples/).
