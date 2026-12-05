"""Filename-parser tests. Names and numbers below are fake."""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from parse_filename import parse_call_filename, strip_bidi  # noqa: E402

TZ = ZoneInfo("Asia/Jerusalem")


@pytest.mark.parametrize(
    "name, label, when",
    [
        (
            "שיחה מרפאת שיניים הרמוניה_261209_083000.m4a",
            "מרפאת שיניים הרמוניה",
            datetime(2026, 12, 9, 8, 30, 0, tzinfo=TZ),
        ),
        (
            "שיחה יוסי בדיקה_261101_091500.mp3",
            "יוסי בדיקה",
            datetime(2026, 11, 1, 9, 15, 0, tzinfo=TZ),
        ),
        (
            "שיחה Example Clinic_261209_083000.amr",
            "Example Clinic",
            datetime(2026, 12, 9, 8, 30, 0, tzinfo=TZ),
        ),
        (
            "שיחה מרפאת דוגמה_261209_083000_b.m4a",
            "מרפאת דוגמה",
            datetime(2026, 12, 9, 8, 30, 0, tzinfo=TZ),
        ),
    ],
)
def test_parses_samsung_pattern(name, label, when):
    parsed = parse_call_filename(name)
    assert parsed is not None
    assert parsed.label == label
    assert parsed.recorded_at == when


def test_path_and_suffix():
    parsed = parse_call_filename("/tmp/inbox/שיחה מרפאת דוגמה_261209_083000_b.m4a")
    assert parsed is not None
    assert parsed.suffix == "b"
    assert parsed.extension == "m4a"


def test_bidi_marks_around_a_fake_number():
    # 555 numbers are reserved / fictional. Bidi marks appear on some Android builds.
    raw = "שיחה \u202d055-555-0100\u202c_261209_083000.m4a"
    parsed = parse_call_filename(raw)
    assert parsed is not None
    assert "055-555-0100" in parsed.label
    assert "\u202d" not in parsed.label
    assert parsed.recorded_at.hour == 8


def test_strip_bidi_is_idempotent_on_plain_text():
    assert strip_bidi("שיחה מרפאת דוגמה") == "שיחה מרפאת דוגמה"


def test_rejects_unrelated_or_invalid_dates():
    assert parse_call_filename("notes.txt") is None
    assert parse_call_filename("שיחה בלי תאריך.m4a") is None
    assert parse_call_filename("שיחה מרפאת דוגמה_261332_083000.m4a") is None  # month 13
    assert parse_call_filename("שיחה מרפאת דוגמה_261209_256000.m4a") is None  # hour 25
