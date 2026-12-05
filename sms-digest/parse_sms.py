#!/usr/bin/env python3
"""Parse SMS Backup & Restore XML into JSON for an LLM digest.

Reads <sms> nodes (date, address, body, type), optional date window, and
masks one-time verification codes in the body field.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("Asia/Jerusalem")

# Android SMS type: 1 = inbox, 2 = sent, 3 = draft, 4 = outbox, 5 = failed, 6 = queued
TYPE_LABEL = {
    "1": "inbox",
    "2": "sent",
    "3": "draft",
    "4": "outbox",
    "5": "failed",
    "6": "queued",
}

# Common OTP phrasing in English and Hebrew, then 4–8 digits.
OTP_RE = re.compile(
    r"(?i)("
    r"(?:verification\s+code|auth(?:entication)?\s+code|one[-\s]?time\s+(?:code|password|pin)|"
    r"otp|pin(?:\s*code)?|passcode|security\s+code|"
    r"your\s+code(?:\s+is)?|code(?:\s+is)?|"
    r"קוד(?:\s+ה?(?:אימות|כניסה|חד(?: פעמי)?|סודי))?|"
    r"סיסמה(?:\s+חד(?: פעמית)?)?|"
    r"קודך"
    r")"
    r"\s*(?:is|:|הוא|:)??\s*"
    r")(\d{4,8})"
)

# Standalone "code 123456" already covered; also mask "123-456" style after those words.
OTP_DASH_RE = re.compile(
    r"(?i)((?:verification\s+code|otp|code|קוד(?:\s+ה?אימות)?)\s*(?:is|:|הוא)?\s*)(\d{3}[- ]\d{3,4})"
)


def mask_otp(body: str) -> tuple[str, bool]:
    """Return (masked_body, whether_anything_was_masked)."""
    if not body:
        return body, False
    masked = OTP_DASH_RE.sub(r"\1[CODE]", body)
    masked = OTP_RE.sub(r"\1[CODE]", masked)
    return masked, masked != body


def parse_bound(value: str | None, *, end_of_day: bool) -> int | None:
    """Parse --since/--until as epoch milliseconds or an ISO date / datetime."""
    if value is None:
        return None
    value = value.strip()
    if re.fullmatch(r"\d{11,13}", value):
        n = int(value)
        return n if n > 1_000_000_000_000 else n * 1000
    if re.fullmatch(r"\d{10}", value):
        return int(value) * 1000
    # Date only: YYYY-MM-DD
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        dt = datetime.fromisoformat(value).replace(tzinfo=LOCAL_TZ)
        if end_of_day:
            dt = dt.replace(hour=23, minute=59, second=59, microsecond=999000)
        return int(dt.timestamp() * 1000)
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=LOCAL_TZ)
    return int(dt.timestamp() * 1000)


def format_local(ms: int) -> str:
    dt = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).astimezone(LOCAL_TZ)
    return dt.isoformat()


def parse_smses(
    path: Path, since_ms: int | None, until_ms: int | None
) -> dict[str, Any]:
    tree = ET.parse(path)
    root = tree.getroot()
    messages: list[dict[str, Any]] = []
    skipped_out_of_window = 0
    skipped_other = 0

    for el in root.iter("sms"):
        date_raw = el.attrib.get("date", "").strip()
        if not date_raw.isdigit():
            skipped_other += 1
            continue
        date_ms = int(date_raw)
        if since_ms is not None and date_ms < since_ms:
            skipped_out_of_window += 1
            continue
        if until_ms is not None and date_ms > until_ms:
            skipped_out_of_window += 1
            continue

        body = el.attrib.get("body", "")
        masked, otp_masked = mask_otp(body)
        type_raw = el.attrib.get("type", "")
        messages.append(
            {
                "date": format_local(date_ms),
                "date_ms": date_ms,
                "address": el.attrib.get("address", ""),
                "direction": TYPE_LABEL.get(type_raw, "unknown"),
                "type": int(type_raw) if type_raw.isdigit() else type_raw,
                "body": masked,
                "otp_masked": otp_masked,
            }
        )

    messages.sort(key=lambda m: m["date_ms"])
    return {
        "source": str(path),
        "timezone": "Asia/Jerusalem",
        "window": {
            "since": format_local(since_ms) if since_ms is not None else None,
            "until": format_local(until_ms) if until_ms is not None else None,
        },
        "count": len(messages),
        "skipped_out_of_window": skipped_out_of_window,
        "messages": messages,
    }


def main() -> int:
    p = argparse.ArgumentParser(
        description="Parse SMS Backup & Restore XML to JSON for an LLM digest."
    )
    p.add_argument("xml", type=Path, help="Path to an sms-*.xml backup")
    p.add_argument(
        "--since",
        help="Inclusive lower bound (ISO date/datetime or epoch ms)",
    )
    p.add_argument(
        "--until",
        help="Inclusive upper bound (ISO date/datetime or epoch ms)",
    )
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Write JSON to this file instead of stdout",
    )
    args = p.parse_args()

    if not args.xml.is_file():
        print(f"error: file not found: {args.xml}", file=sys.stderr)
        return 1

    try:
        since_ms = parse_bound(args.since, end_of_day=False)
        until_ms = parse_bound(args.until, end_of_day=True)
    except ValueError as exc:
        print(f"error: invalid date bound: {exc}", file=sys.stderr)
        return 2

    try:
        payload = parse_smses(args.xml, since_ms, until_ms)
    except ET.ParseError as exc:
        print(f"error: invalid XML: {exc}", file=sys.stderr)
        return 1

    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
