# SMS digest

Turn an [SMS Backup & Restore](https://www.syncstech.com/) XML export into JSON that an LLM can summarize.

`parse_sms.py` is a small, dependency-free script. It reads `<sms>` nodes (`date`, `address`, `body`, `type`), optional `--since` / `--until` bounds, and **masks one-time verification codes** in the `body` field (`otp_masked: true` when a code was replaced with `[CODE]`).

```sh
python3 parse_sms.py sample.xml --since 2026-12-01 --until 2026-12-05
```

`--since` and `--until` accept an ISO date (`YYYY-MM-DD`, interpreted in Asia/Jerusalem), an ISO datetime, or epoch milliseconds. Type `1` is inbox, type `2` is sent.

`sample.xml` is synthetic (fake numbers and messages) and is the only SMS file in this repository.

## Grok Bot routine flow

1. The phone app **SMS Backup & Restore** writes a new `sms-*.xml` file to a Google Drive folder.
2. A Grok Bot routine watches that folder for new backups (files already present at save time are the baseline).
3. The new XML is parsed with `parse_sms.py`, limited to the window since the previous backup.
4. The bot writes a short **important-message digest** in chat: appointments, bills, banks, deliveries, government mail, and messages from people that still need a reply.
5. One-time codes are masked and are not listed as action items. The routine never sends SMS, never replies, and never changes or deletes the backup files.

This repository does not include real backups or message content.

## Privacy

Treat real `sms-*.xml` exports as sensitive. Keep them out of git. The parser's output is meant for a private digest, not for publication.
