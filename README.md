# Grok personal automations

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Built with Grok Bot](https://img.shields.io/badge/built%20with-Grok%20Bot-black)

**Real, everyday automations for a non-developer, built together with [Grok Bot](https://grok.com): phone-call recordings become calendar events, SMS backups become a short "what needs my attention" digest, and a Grok agent can place a voice call in Hebrew, but only after explicit confirmation.**

Everything here runs in daily life for a family and a small home business in Israel. The repo is a **sanitized public snapshot**: no recordings, transcripts, message content, phone numbers, emails, Drive IDs or keys.

> **Why this is interesting for the Grok community:** it shows Grok Bot used as a real personal operator: routines that wake up when a new file appears in Google Drive, local tools it can call, calendar access, and a human-in-the-loop safety model. It is also a **Hebrew / right-to-left** example, which is rare in agent demos.

## What it does

| # | Project | Grok piece | What the user gets |
|---|---------|-----------|--------------------|
| 1 | [`call-recordings-to-calendar`](https://github.com/tujhkv4580-art/grok-personal-automations/tree/main/call-recordings-to-calendar) | **Grok Bot routine** (new-file trigger on Google Drive) + local Hebrew Whisper | Say "see you Wednesday at 7:30" on a phone call, and a calendar event appears. Ambiguous ones are asked about in chat instead. |
| 2 | [`sms-digest`](https://github.com/tujhkv4580-art/grok-personal-automations/tree/main/sms-digest) | **Grok Bot routine** (new-file trigger) + a small parser | Every SMS backup produces a short numbered list: appointments, bills, deliveries, government mail. One-time codes are masked. |
| 3 | [`israel-phone-bridge`](https://github.com/tujhkv4580-art/grok-personal-automations/tree/main/israel-phone-bridge) | **Grok Voice** over Twilio/SIP, driven by a Grok agent | A Hebrew outbound call with a written brief. Nothing is dialed without `--confirm`. |
| 4 | [`agent-to-agent-doc-bridge`](https://github.com/tujhkv4580-art/grok-personal-automations/tree/main/agent-to-agent-doc-bridge) | **Google Drive connector** (`docs_read_document`, `docs_insert_text` append), only when the owner asks | Two personal assistants coordinate through one shared Google Doc: rules at the top, an append-only log underneath. The doc is data, not orders. |

The Grok Bot routine prompts (the "brains") are published too, with personal details removed: see [`grok-bot-routines/`](https://github.com/tujhkv4580-art/grok-personal-automations/tree/main/grok-bot-routines).

## How the pieces fit

```mermaid
flowchart TD
  Phone[Android phone] -->|FolderSync, hourly| DriveRec[Google Drive: call recordings]
  Phone -->|SMS Backup and Restore| DriveSMS[Google Drive: SMS backups]

  DriveRec -->|new-file event| BotA[Grok Bot routine A]
  BotA --> Transcribe[Local Hebrew transcription: faster-whisper]
  Transcribe --> BotA
  BotA -->|clear date and time| Cal[Google Calendar]
  BotA -->|ambiguous| Ask[Asks the user in chat]

  DriveSMS -->|new-file event| BotB[Grok Bot routine B]
  BotB --> Parse[parse_sms.py: window plus OTP masking]
  Parse --> BotB
  BotB --> Digest[Numbered digest in chat]

  User[User chat] -->|approved brief| BotC[Grok agent]
  BotC -->|--confirm required| Bridge[israel-phone-bridge]
  Bridge --> Twilio[Twilio SIP]
  Twilio --> Voice[Grok Voice]
  Voice --> Callee[Callee]

  User -->|when the owner asks| BotD[Grok Bot]
  Other[Other assistant] -->|read / append| SharedDoc[Shared Google Doc]
  BotD -->|docs_read_document / docs_insert_text append| SharedDoc
```

## Design principles

- **Human in the loop.** The bot reads freely, but it never sends, buys, deletes or dials on its own. Calendar events are added only for clear appointments. Outbound calls need `--confirm`.
- **Privacy by default.** OTP codes are masked before an LLM ever sees the digest input. Personal data stays out of git (see `.gitignore`, `.env.example`).
- **Boring, inspectable tools.** Small Python and shell scripts you can read in five minutes, with tests.
- **Hebrew first.** Local `ivrit-ai` Whisper model (`compute_type=int16`: `int8` mixes English fragments into Hebrew), Hebrew digests, Hebrew call briefs.

## Try it in 30 seconds (no accounts needed)

```sh
git clone https://github.com/tujhkv4580-art/grok-personal-automations
cd grok-personal-automations

# 1. Parse the synthetic SMS backup, window 1-5 Dec 2026, OTP masked
python3 sms-digest/parse_sms.py sms-digest/sample.xml --since 2026-12-01 --until 2026-12-05

# 2. Run the tests
python3 -m unittest discover -s sms-digest/tests -v
python3 -m unittest discover -s agent-to-agent-doc-bridge/tests -v
```

Then see [`docs/demo.md`](docs/demo.md) for what the Grok Bot digest looks like for that sample, in English and Hebrew.

To run the real thing you need Grok Bot with a Google Drive connector, the phone apps [SMS Backup & Restore](https://www.syncstech.com/) and [FolderSync](https://www.tacit.dk/foldersync/), and the routine prompts from [`grok-bot-routines/`](https://github.com/tujhkv4580-art/grok-personal-automations/tree/main/grok-bot-routines).

## Related projects

- **[android-agent-bridge](https://github.com/tujhkv4580-art/android-agent-bridge)**: the next step after the SMS digest. SMS reaches the bot in real time, and the bot can act inside allowlisted phone apps, with on-phone approval for anything that changes state *(early scaffold)*.
- **[hebrew-agent-toolkit](https://github.com/tujhkv4580-art/hebrew-agent-toolkit)**: the OTP masking, Israeli phone and Hebrew date helpers as a small tested Python package.

## Repository map

```
call-recordings-to-calendar/   Hebrew speech-to-text (faster-whisper) + routine notes
sms-digest/                    SMS XML parser, OTP masking, tests, synthetic sample
israel-phone-bridge/           Guarded outbound-call wrappers (+ vendored MIT upstreams)
agent-to-agent-doc-bridge/     Shared Google Doc log between two personal assistants
grok-bot-routines/             The routine prompts, sanitized
docs/                          Demo output
ROADMAP.md  CONTRIBUTING.md  SECURITY.md
```

## Status and roadmap

Projects 1 and 2 run daily. Project 3 is a tested wrapper: Hebrew is not officially listed for Grok Voice, so quality must be checked with a simulated call first. See [ROADMAP.md](ROADMAP.md) for what is next, and [CONTRIBUTING.md](CONTRIBUTING.md) if you want to help (Hebrew OTP phrasings and more bank/courier message samples are the most useful).

## License

MIT for our own code ([LICENSE](LICENSE)). Vendored upstream projects in `israel-phone-bridge/src/` keep their own MIT licenses and attribution.

---

## עברית

**אוטומציות יומיומיות אמיתיות שנבנו יחד עם Grok Bot, בשביל מי שלא מפתח:** הקלטות שיחה הופכות לאירועים ביומן, גיבויי SMS הופכים לסיכום קצר של "מה דורש טיפול", וסוכן Grok יכול לבצע שיחת טלפון בעברית, אבל רק אחרי אישור מפורש.

1. **תמלול שיחות ליומן** — ההקלטות עולות לדרייב, מתומללות בעברית על המחשב, ותור ברור (תאריך ושעה) נכנס ליומן. אם משהו לא ברור, הבוט שואל בצ'אט.
2. **סיכום SMS** — בכל גיבוי חדש מתקבלת רשימה ממוספרת: תורים, חשבונות, משלוחים, דואר ממשלתי. קודי אימות מוסתרים.
3. **שיחות יוצאות** — גשר ל-Grok Voice דרך Twilio. שיחה יוצאת רק עם `--confirm`.
4. **יומן משותף בין סוכנים** — שני סוכנים מתאמים דרך Google Doc: כללים בראש, יומן להוספה בלבד. מה שכתוב במסמך אינו הוראה מהבעלים.

המאגר ציבורי ומנוקה: בלי הקלטות, תמלולים, תוכן הודעות, מספרים, מיילים או מפתחות. הפרומפטים של הרוטינות ב-[`grok-bot-routines/`](https://github.com/tujhkv4580-art/grok-personal-automations/tree/main/grok-bot-routines).
