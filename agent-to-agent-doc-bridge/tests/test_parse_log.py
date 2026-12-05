"""Tests for log_bridge.py. Run from the repo root:

    python3 -m unittest discover -s agent-to-agent-doc-bridge/tests -v
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import log_bridge  # noqa: E402

SAMPLE = (ROOT / "sample_log.md").read_text(encoding="utf-8")
TZ = ZoneInfo("Asia/Jerusalem")
SECRET = "test-secret-0123456789"


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.entries = log_bridge.parse_log(SAMPLE)

    def test_skips_rules_and_finds_four_entries(self):
        self.assertEqual(len(self.entries), 4)
        self.assertEqual([e.author for e in self.entries],
                         ["Instinct", "Grok Bot", "Grok Bot", "Instinct"])

    def test_does_not_treat_rules_hashes_as_entries(self):
        authors = {e.author for e in self.entries}
        self.assertNotIn("כללים", "".join(authors))

    def test_timestamp_and_timezone(self):
        first = self.entries[0]
        self.assertEqual(first.date, "2026-12-04")
        self.assertEqual(first.time, "09:00")
        self.assertEqual(first.tz, "Asia/Jerusalem")
        self.assertEqual(first.timestamp(), datetime(2026, 12, 4, 9, 0, tzinfo=TZ))

    def test_body_keeps_inner_blank_lines_and_drops_sig_line(self):
        signed = self.entries[2]
        self.assertEqual(
            signed.signature,
            "0000000000000000000000000000000000000000000000000000000000000000",
        )
        self.assertNotIn("sig:", signed.body)
        self.assertIn("second paragraph", signed.body)
        self.assertIn("\n\n", signed.body)

    def test_since_inclusive(self):
        since = datetime(2026, 12, 5, 20, 15, tzinfo=TZ)
        got = log_bridge.entries_since(self.entries, since)
        self.assertEqual([e.time for e in got], ["20:15", "21:02"])

    def test_since_naive_uses_jerusalem(self):
        got = log_bridge.entries_since(self.entries, datetime(2026, 12, 5, 21, 0))
        self.assertEqual([e.time for e in got], ["21:02"])


class FormatAndSignTests(unittest.TestCase):
    def test_roundtrip(self):
        text = log_bridge.format_entry(
            "Grok Bot",
            "Result: compared the two lists. No action taken.",
            when=datetime(2026, 12, 5, 20, 15, tzinfo=TZ),
            secret=SECRET,
        )
        entries = log_bridge.parse_log("## יומן\n\n" + text)
        self.assertEqual(len(entries), 1)
        e = entries[0]
        self.assertEqual(e.author, "Grok Bot")
        self.assertEqual(e.body, "Result: compared the two lists. No action taken.")
        self.assertTrue(log_bridge.verify_entry(e, SECRET))
        self.assertFalse(log_bridge.verify_entry(e, "other-secret-xxxxxx"))

    def test_tampered_body_fails_verify(self):
        text = log_bridge.format_entry(
            "Instinct", "ok",
            when=datetime(2026, 12, 5, 8, 0, tzinfo=TZ),
            secret=SECRET,
        )
        tampered = text.replace("\nok\n", "\nTAMPERED\n")
        e = log_bridge.parse_log("## Log\n" + tampered)[0]
        self.assertFalse(log_bridge.verify_entry(e, SECRET))

    def test_refuses_otp_password_card_and_id(self):
        pairs = [
            ("Your verification code is 123456", "one-time_code"),
            ("קוד האימות שלך הוא 482913", "one-time_code"),
            ("password is hunter2", "password_or_secret"),
            ("credit card 4111 1111 1111 1111", "card_number"),
            ("מספר זהות 123456789", "id_number"),
        ]
        for body, reason in pairs:
            with self.subTest(body=body):
                reasons = log_bridge.secret_reasons(body)
                self.assertIn(reason, reasons)
                with self.assertRaises(ValueError):
                    log_bridge.format_entry("Grok Bot", body)

    def test_allows_ordinary_info(self):
        body = "Appointment on 9.12 at 07:30. Package AA000000000ZZ is at the pickup point. Payment of 19.00 received."
        self.assertEqual(log_bridge.secret_reasons(body), [])
        text = log_bridge.format_entry("Grok Bot", body, when=datetime(2026, 12, 5, 21, 0, tzinfo=TZ))
        self.assertIn("07:30", text)
        self.assertNotIn("sig:", text)


class CliTests(unittest.TestCase):
    def test_parse_since(self):
        out = subprocess.run(
            [sys.executable, str(ROOT / "log_bridge.py"), "parse", str(ROOT / "sample_log.md"),
             "--since", "2026-12-05 21:00"],
            check=True, capture_output=True, text=True,
        ).stdout
        self.assertIn("Instinct", out)
        self.assertNotIn("20:15", out)

    def test_format_refuses_secret_on_cli(self):
        r = subprocess.run(
            [sys.executable, str(ROOT / "log_bridge.py"), "format",
             "--author", "Grok Bot", "--body", "סיסמה היא 99secret"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("secret", r.stderr.lower() + r.stdout.lower())

    def test_format_dry_and_parse(self):
        env = {**subprocess.os.environ, "LOG_HMAC_SECRET": SECRET}
        text = subprocess.run(
            [sys.executable, str(ROOT / "log_bridge.py"), "format",
             "--author", "Grok Bot", "--body", "Question: is the slot still free?", "--sign"],
            check=True, capture_output=True, text=True, env=env,
        ).stdout
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("## יומן\n\n" + text)
            path = f.name
        try:
            out = subprocess.run(
                [sys.executable, str(ROOT / "log_bridge.py"), "parse", path, "--verify", "--json"],
                check=True, capture_output=True, text=True, env=env,
            ).stdout
        finally:
            Path(path).unlink()
        self.assertIn('"sig_ok": true', out)


if __name__ == "__main__":
    unittest.main()
