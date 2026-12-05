# Grok personal automations

A set of small, practical automations built with [Grok](https://grok.com) and [Grok Bot](https://grok.com). They help a non-developer in Israel run everyday family and business admin: turning phone-call recordings into calendar events, summarizing important SMS messages, and placing outbound voice calls in Hebrew through Twilio and Grok Voice.

This repository is a **sanitized, public snapshot** of the tools. It does not contain recordings, transcripts, SMS content, phone numbers, email addresses, Drive folder IDs, API keys, or other personal data.

## The three projects

1. **[call-recordings-to-calendar](call-recordings-to-calendar/)** — Local Hebrew speech-to-text with `faster-whisper` and the `ivrit-ai/whisper-large-v3-turbo-ct2` model (`compute_type=int16`). A Grok Bot routine watches a Google Drive folder that [FolderSync](https://www.tacit.dk/foldersync/) updates from the phone, transcribes new recordings, and adds clear appointments to Google Calendar.
2. **[sms-digest](sms-digest/)** — Parses [SMS Backup & Restore](https://www.syncstech.com/) XML, filters a date window, masks one-time codes, and emits JSON for an LLM to turn into a short “important messages” digest in chat.
3. **[israel-phone-bridge](israel-phone-bridge/)** — Wrappers around two open-source bridges so a Grok agent can place outbound calls in Israel, in Hebrew, with a hard safety guard (nothing is dialed without an explicit `--confirm`).

Our own code in this repository is released under the [MIT License](LICENSE). Vendored upstream projects keep their own licenses and attribution (see [israel-phone-bridge](israel-phone-bridge/)).

## Architecture

```mermaid
flowchart TD
  Phone[Phone] -->|FolderSync, hourly| DriveRec[Google Drive: call recordings]
  Phone -->|SMS Backup and Restore| DriveSMS[Google Drive: SMS backups]
  DriveRec -->|new-file watcher| Transcribe[Local Hebrew transcription]
  Transcribe --> Extract[Extract appointments]
  Extract -->|clear date and time| Cal[Google Calendar]
  Extract -->|ambiguous| Ask[Ask in chat]
  DriveSMS -->|new SMS XML backup| Parse[Parse, filter, mask OTP codes]
  Parse --> Digest[Important-message digest in chat]
  Operator[Grok Bot] -->|approved brief only| Bridge[Israel phone bridge]
  Bridge --> Twilio[Twilio]
  Twilio --> Voice[Grok Voice]
  Voice --> Callee[Callee]
```

## Privacy

- Recordings, transcripts, and real SMS bodies stay off this repository and are not published.
- Calendar events are added only when the date and time are clear; otherwise the routine asks first.
- SMS digests mask one-time verification codes and skip them as action items.
- Outbound calls require an explicit confirm flag, and the agent is instructed not to claim to be human, agree to payments, or share ID or payment details.
- Configure secrets in a local `.env` file (see `.env.example` files). Never commit `.env`, tokens, or keys.

## Hebrew / עברית

שלושה כלים שנבנו עם Grok ו-Grok Bot, לניהול יומיומי:

1. **תמלול שיחות ליומן** — הקלטות מהטלפון עולות לדרייב, מתומללות בעברית על המחשב, ותורים ברורים נכנסים ליומן.
2. **סיכום SMS** — בכל גיבוי חדש מתקבל סיכום קצר של הודעות חשובות (תורים, חשבונות, משלוחים). קודי אימות מוסתרים.
3. **שיחות יוצאות** — גשר לשיחה בעברית דרך Twilio ו-Grok Voice. שיחה אמיתית יוצאת רק אחרי אישור מפורש.

המאגר הזה ציבורי ומנוקה: בלי הקלטות, תמלולים, תוכן SMS, מספרים, מיילים או מפתחות.
