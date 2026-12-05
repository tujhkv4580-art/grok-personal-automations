# Contributing

Small, practical improvements are welcome.

Useful contributions
- Hebrew (or other RTL language) OTP and notification phrasings that `sms-digest/parse_sms.py` misses. Add a failing test first.
- Synthetic sample messages (never real ones).
- Better routine prompts in `grok-bot-routines/`.

Rules
- **Never commit personal data**: no real SMS, recordings, transcripts, phone numbers, emails, Drive IDs, API keys. Use fake data (`+1555555xxxx`).
- Keep tools read-only by default; anything that sends, buys, deletes or dials needs an explicit confirmation flag.
- Run `python3 -m unittest discover -s sms-digest/tests -v` before opening a PR.
