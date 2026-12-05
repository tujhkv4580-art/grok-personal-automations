# Routine: call recordings to calendar

The full, sanitized template (event source, placeholders, and prompt) lives next to the engine:

[call-recordings-to-calendar/prompts/routine-template.md](https://github.com/tujhkv4580-art/grok-personal-automations/blob/main/call-recordings-to-calendar/prompts/routine-template.md)

**Trigger:** a **new file** in the Google Drive folder that FolderSync fills (one-way, from `/storage/emulated/0/Recordings/Call`). The check is metadata only; the agent starts only when a new file arrives.

**Output:** a calendar event on the primary calendar when the date and time are clear (no attendees, duplicates skipped). Otherwise a question in chat, or silence.
