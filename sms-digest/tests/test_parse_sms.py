"""Tests for parse_sms.py. Run: python3 -m unittest discover -s sms-digest/tests -v"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import parse_sms  # noqa: E402

SAMPLE = HERE.parent / "sample.xml"


class MaskOtpTests(unittest.TestCase):
    def test_english_code_is_masked(self):
        masked, changed = parse_sms.mask_otp("Your verification code is 123456. Do not share.")
        self.assertTrue(changed)
        self.assertNotIn("123456", masked)
        self.assertIn("[CODE]", masked)

    def test_hebrew_code_is_masked(self):
        masked, changed = parse_sms.mask_otp("קוד האימות שלך הוא 482913")
        self.assertTrue(changed)
        self.assertNotIn("482913", masked)

    def test_dashed_code_is_masked(self):
        masked, changed = parse_sms.mask_otp("Your code: 123-456")
        self.assertTrue(changed)
        self.assertNotIn("123-456", masked)

    def test_plain_message_is_untouched(self):
        text = "Reminder: appointment on 9 December at 07:30."
        masked, changed = parse_sms.mask_otp(text)
        self.assertFalse(changed)
        self.assertEqual(masked, text)

    def test_empty_body(self):
        self.assertEqual(parse_sms.mask_otp(""), ("", False))


class BoundTests(unittest.TestCase):
    def test_none(self):
        self.assertIsNone(parse_sms.parse_bound(None, end_of_day=False))

    def test_epoch_ms_passthrough(self):
        self.assertEqual(parse_sms.parse_bound("1796105700000", end_of_day=False), 1796105700000)

    def test_epoch_seconds_converted(self):
        self.assertEqual(parse_sms.parse_bound("1796105700", end_of_day=False), 1796105700000)

    def test_end_of_day_is_later_than_start(self):
        start = parse_sms.parse_bound("2026-12-01", end_of_day=False)
        end = parse_sms.parse_bound("2026-12-01", end_of_day=True)
        self.assertEqual(end - start, 24 * 3600 * 1000 - 1)  # 23:59:59.999

    def test_invalid_raises(self):
        with self.assertRaises(ValueError):
            parse_sms.parse_bound("not-a-date", end_of_day=False)


class ParseFileTests(unittest.TestCase):
    def test_sample_window(self):
        since = parse_sms.parse_bound("2026-12-01", end_of_day=False)
        until = parse_sms.parse_bound("2026-12-06", end_of_day=True)
        data = parse_sms.parse_smses(SAMPLE, since, until)
        self.assertEqual(data["count"], 5)
        self.assertEqual(data["skipped_out_of_window"], 1)
        dates = [m["date_ms"] for m in data["messages"]]
        self.assertEqual(dates, sorted(dates))

    def test_sample_masks_code_and_never_leaks_it(self):
        data = parse_sms.parse_smses(SAMPLE, None, None)
        blob = json.dumps(data, ensure_ascii=False)
        self.assertNotIn("123456", blob)
        self.assertTrue(any(m["otp_masked"] for m in data["messages"]))

    def test_only_the_code_message_is_masked(self):
        data = parse_sms.parse_smses(SAMPLE, None, None)
        self.assertEqual(sum(m["otp_masked"] for m in data["messages"]), 1)

    def test_direction_labels(self):
        data = parse_sms.parse_smses(SAMPLE, None, None)
        self.assertEqual({m["direction"] for m in data["messages"]}, {"inbox", "sent"})

    def test_cli_outputs_valid_json(self):
        out = subprocess.run(
            [sys.executable, str(HERE.parent / "parse_sms.py"), str(SAMPLE), "--since", "2026-12-01"],
            capture_output=True, text=True, check=True,
        ).stdout
        self.assertEqual(json.loads(out)["timezone"], "Asia/Jerusalem")

    def test_cli_missing_file_exit_code(self):
        r = subprocess.run(
            [sys.executable, str(HERE.parent / "parse_sms.py"), "nope.xml"],
            capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
