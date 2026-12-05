#!/usr/bin/env python3
"""Parse Samsung/Android call-recording filenames of the form:

    שיחה <label>_YYMMDD_HHMMSS.m4a

The label is a contact name, a number, or whatever the phone wrote.
This module does not read audio. It only parses the filename.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_TZ = ZoneInfo("Asia/Jerusalem")

# Invisible bidi marks often wrap a phone number in the filename.
_BIDI = dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\ufeff"), None)

# Optional suffix such as _b when two files share the same second.
_FILENAME = re.compile(
    r"^שיחה\s+(?P<label>.+?)_(?P<date>\d{6})_(?P<time>\d{6})(?P<suffix>_[A-Za-z0-9]+)?\.(?P<ext>\w+)$"
)


@dataclass(frozen=True)
class CallFilename:
    label: str
    recorded_at: datetime
    suffix: str | None
    extension: str
    original: str


def strip_bidi(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(_BIDI).strip()


def parse_call_filename(name: str, tz: ZoneInfo = DEFAULT_TZ) -> CallFilename | None:
    """Return a CallFilename, or None if the name does not match the pattern."""
    raw = Path(name).name
    cleaned = strip_bidi(raw)
    m = _FILENAME.match(cleaned)
    if not m:
        return None
    date, time = m.group("date"), m.group("time")
    year = 2000 + int(date[0:2])
    month, day = int(date[2:4]), int(date[4:6])
    hour, minute, second = int(time[0:2]), int(time[2:4]), int(time[4:6])
    try:
        recorded_at = datetime(year, month, day, hour, minute, second, tzinfo=tz)
    except ValueError:
        return None
    suffix = m.group("suffix")
    return CallFilename(
        label=m.group("label").strip(),
        recorded_at=recorded_at,
        suffix=suffix[1:] if suffix else None,
        extension=m.group("ext").lower(),
        original=raw,
    )


def main() -> int:
    import sys

    if len(sys.argv) < 2:
        print("Usage: parse_filename.py <filename> [...]", file=sys.stderr)
        return 2
    status = 0
    for arg in sys.argv[1:]:
        parsed = parse_call_filename(arg)
        if parsed is None:
            print(f"unrecognized: {arg}", file=sys.stderr)
            status = 1
            continue
        print(f"{parsed.recorded_at.isoformat()}\t{parsed.label}\t{parsed.original}")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
