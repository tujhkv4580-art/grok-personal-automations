# Demo: SMS digest for the synthetic sample

Input: [`sms-digest/sample.xml`](../sms-digest/sample.xml), which contains 6 **fake** messages. The routine parses a window with `parse_sms.py` (one-time code masked) and Grok Bot writes the digest.

## Parser output (excerpt)

```json
{ "date": "2026-12-01T18:40:00+02:00", "direction": "inbox",
  "body": "Your verification code is [CODE]. Do not share this code.",
  "otp_masked": true }
```

## Digest the bot posts (illustrative, written from the synthetic sample)

**English**

1. **Appointment, Wed 9 Dec, 07:30**, main clinic. You already replied that you will come. Suggested: add to calendar.
2. **Package waiting at the pickup point.** Bring the message when you collect it.
3. **Payment of 19.00 received.** Nothing to do, keep for records.

(Ignored: a verification code, and an old store newsletter.)

**עברית**

1. **תור ביום רביעי 9.12 בשעה 07:30**, במרפאה. כבר ענית שתגיע. מומלץ להוסיף ליומן.
2. **חבילה ממתינה בנקודת האיסוף.** להביא את ההודעה בעת האיסוף.
3. **התקבל תשלום של 19.00.** אין מה לעשות, לשמור לתיעוד.

(לא נכללו: קוד אימות ופרסומת ישנה מחנות.)

> The digest wording comes from the Grok Bot run; the parser and masking are deterministic code covered by tests.
