# Eval set

A few synthetic, labeled cases for the SMS digest and the shared-doc parser. They are fixtures, not production data, and they contain no real numbers, emails or document ids.

```sh
pip install pytest
python3 -m pytest -q eval sms-digest agent-to-agent-doc-bridge
```

- `sms_digest_cases.json` — bodies labeled `needs_action` or `ignore`. OTP cases must be masked. A tiny keyword baseline in `test_eval.py` is a smoke test only; the real digest is written by Grok Bot.
- `doc_bridge_cases.json` — entries that must parse, and bodies that must be refused (password, OTP, card, ID number).

This closes the "tiny eval set" item on the roadmap. It is not yet a cross-model quality benchmark.
