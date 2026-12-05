#!/usr/bin/env python3
"""Parse and (optionally) append signed entries in a shared agent-coordination log.

The document itself is a Google Doc. This script:

- formats and parses the append-only log section (no Google account needed);
- optionally signs an entry with HMAC-SHA256 so later reads can spot edits;
- refuses to append text that looks like a password, one-time code, card
  number or national ID;
- can append to a real Google Doc when GOOGLE_DOCUMENT_ID and application
  credentials are set (see .env.example).

Entry format (plain text, one heading per entry)::

    ### 2026-12-05 20:15 Asia/Jerusalem — Agent Name
    sig: hmac-sha256:<hex>    # optional
    <body, one or more lines>

The parser is the source of truth; keep this format stable.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_TZ = "Asia/Jerusalem"
HEADING_RE = re.compile(
    r"^###\s+"
    r"(?P<date>\d{4}-\d{2}-\d{2})\s+"
    r"(?P<time>\d{2}:\d{2}(?::\d{2})?)\s+"
    r"(?P<tz>\S+)\s+"
    r"[—–-]\s+"
    r"(?P<author>.+?)\s*$"
)
SIG_RE = re.compile(r"^sig:\s*hmac-sha256:([0-9a-f]{64})\s*$", re.IGNORECASE)
LOG_START_RE = re.compile(r"^##\s+(יומן|Log)\b", re.IGNORECASE | re.MULTILINE)

# Privacy over recall: a false positive only blocks an append.
OTP_RE = re.compile(
    r"(?i)((?:"
    r"\b(?:verification|auth(?:entication)?|security|confirmation|login)\s+code\b|"
    r"\bone[-\s]?time\s+(?:code|password|pin)\b|"
    r"\b(?:otp|passcode|pin|code)\b|"
    r"קוד|סיסמ[הת]|קודך"
    r")[^\d\n]{0,30}?)(\d{3,4}[- ]\d{3,4}|\d{4,8})"
)
SECRET_PHRASE_RE = re.compile(
    r"(?i)("
    r"password\s*(is|=|:)|passwd\s*=|secret\s*(key|token)?\s*(is|=|:)|"
    r"api[_-]?key\s*(is|=|:)|bearer\s+[A-Za-z0-9\-._~+/]+=*|"
    r"סיסמ(?:ה|ת)\s*(היא|=|:)|מפתח\s+(סודי|api)"
    r")"
)
CARD_LABEL_RE = re.compile(
    r"(?i)(card\s*(number|no\.?)|credit\s*card|pan\b|cvv|cvc|"
    r"כרטיס\s*אשראי|מספר\s*כרטיס|ספרות\s*בגב)"
)
ID_LABEL_RE = re.compile(
    r"(?i)(\b(?:national\s+)?id\s*(?:number|no\.?)|\bssn\b|passport\s*(number|no\.?)|"
    r"תעודת\s*זהות|מספר\s*זהות|מספר\s*ת\"?ז|דרכון)"
)
# 13–19 digits, optional spaces or dashes, not part of a longer digit run.
CARD_DIGITS_RE = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")


@dataclass
class Entry:
    date: str
    time: str
    tz: str
    author: str
    body: str
    signature: str | None
    start_line: int  # 1-based, heading line in the source text

    def timestamp(self) -> datetime:
        fmt = "%Y-%m-%d %H:%M:%S" if self.time.count(":") == 2 else "%Y-%m-%d %H:%M"
        dt = datetime.strptime(f"{self.date} {self.time}", fmt)
        try:
            return dt.replace(tzinfo=ZoneInfo(self.tz))
        except Exception:
            return dt.replace(tzinfo=ZoneInfo(DEFAULT_TZ))

    def canonical(self) -> str:
        """Byte string that a signature covers (heading fields + body)."""
        return f"{self.date} {self.time} {self.tz} | {self.author} | {self.body}"


def sign_canonical(canonical: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_entry(entry: Entry, secret: str) -> bool:
    if not entry.signature or not secret:
        return False
    expected = sign_canonical(entry.canonical(), secret)
    return hmac.compare_digest(expected, entry.signature.lower())


def secret_reasons(text: str) -> list[str]:
    """Why this text must not be written to the shared log. Empty = ok."""
    reasons: list[str] = []
    if OTP_RE.search(text):
        reasons.append("one-time_code")
    if SECRET_PHRASE_RE.search(text):
        reasons.append("password_or_secret")
    if CARD_LABEL_RE.search(text) or CARD_DIGITS_RE.search(text):
        reasons.append("card_number")
    if ID_LABEL_RE.search(text):
        reasons.append("id_number")
    return reasons


def parse_log(text: str) -> list[Entry]:
    """Parse entries from a full document or from the log section only."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    start = 0
    for i, line in enumerate(lines):
        if LOG_START_RE.match(line):
            start = i + 1
            break
    entries: list[Entry] = []
    i = start
    while i < len(lines):
        m = HEADING_RE.match(lines[i])
        if not m:
            i += 1
            continue
        j = i + 1
        signature: str | None = None
        if j < len(lines) and (sm := SIG_RE.match(lines[j])):
            signature = sm.group(1).lower()
            j += 1
        while j < len(lines) and lines[j].strip() == "":
            j += 1
        body_lines: list[str] = []
        while j < len(lines) and not HEADING_RE.match(lines[j]):
            body_lines.append(lines[j])
            j += 1
        body = "\n".join(body_lines).strip("\n")
        # Keep a single trailing newline off; inner blank lines stay.
        body = body.strip()
        entries.append(
            Entry(
                date=m.group("date"),
                time=m.group("time"),
                tz=m.group("tz"),
                author=m.group("author").strip(),
                body=body,
                signature=signature,
                start_line=i + 1,
            )
        )
        i = j
    return entries


def entries_since(entries: list[Entry], since: datetime) -> list[Entry]:
    if since.tzinfo is None:
        since = since.replace(tzinfo=ZoneInfo(DEFAULT_TZ))
    return [e for e in entries if e.timestamp() >= since]


def format_entry(
    author: str,
    body: str,
    *,
    when: datetime | None = None,
    tz_name: str = DEFAULT_TZ,
    secret: str | None = None,
) -> str:
    reasons = secret_reasons(body)
    if reasons:
        raise ValueError("refusing to format an entry that looks like a secret: " + ", ".join(reasons))
    author = author.strip()
    if not author:
        raise ValueError("author is required")
    body = body.strip()
    if not body:
        raise ValueError("body is required")
    tz = ZoneInfo(tz_name)
    when = when or datetime.now(tz)
    if when.tzinfo is None:
        when = when.replace(tzinfo=tz)
    else:
        when = when.astimezone(tz)
    date = when.strftime("%Y-%m-%d")
    time = when.strftime("%H:%M")
    entry = Entry(date, time, tz_name, author, body, None, 0)
    parts = [f"### {date} {time} {tz_name} — {author}"]
    if secret:
        parts.append(f"sig: hmac-sha256:{sign_canonical(entry.canonical(), secret)}")
    parts.append("")
    parts.append(body)
    parts.append("")
    return "\n".join(parts)


def parse_since_arg(value: str, tz_name: str = DEFAULT_TZ) -> datetime:
    value = value.strip()
    tz = ZoneInfo(tz_name)
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=tz)
        except ValueError:
            pass
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=tz)
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=tz)


def _load_docs_service():
    """Build a Google Docs API client from application default credentials."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise SystemExit(
            "The Google client libraries are not installed. "
            "pip install -r agent-to-agent-doc-bridge/requirements.txt"
        ) from exc

    scopes = ["https://www.googleapis.com/auth/documents"]
    token_path = os.environ.get("GOOGLE_TOKEN_PATH", "")
    creds = None
    if token_path and Path(token_path).is_file():
        creds = Credentials.from_authorized_user_file(token_path, scopes)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
    if creds is None:
        import google.auth

        creds, _ = google.auth.default(scopes=scopes)
    return build("docs", "v1", credentials=creds, cache_discovery=False)


def read_document_text(document_id: str) -> str:
    """Return the document as plain text, paragraph by paragraph."""
    service = _load_docs_service()
    doc = service.documents().get(documentId=document_id).execute()
    chunks: list[str] = []
    for el in doc.get("body", {}).get("content", []):
        para = el.get("paragraph")
        if not para:
            continue
        line = "".join(r.get("textRun", {}).get("content", "") for r in para.get("elements", []))
        chunks.append(line)
    return "".join(chunks)


def append_to_document(document_id: str, text: str) -> None:
    """Insert text at the end of the document (before the final newline)."""
    if not text.endswith("\n"):
        text = text + "\n"
    # A leading newline keeps a new heading from gluing to the previous line.
    if not text.startswith("\n"):
        text = "\n" + text
    service = _load_docs_service()
    doc = service.documents().get(documentId=document_id).execute()
    content = doc.get("body", {}).get("content", [])
    if not content:
        raise RuntimeError("document body is empty")
    end_index = content[-1]["endIndex"] - 1
    service.documents().batchUpdate(
        documentId=document_id,
        body={"requests": [{"insertText": {"location": {"index": end_index}, "text": text}}]},
    ).execute()


def _print_entries(entries: list[Entry], *, verify_secret: str | None) -> None:
    for e in entries:
        verified = ""
        if e.signature:
            if verify_secret:
                verified = "  [sig ok]" if verify_entry(e, verify_secret) else "  [sig INVALID]"
            else:
                verified = "  [sig present]"
        print(f"### {e.date} {e.time} {e.tz} — {e.author}{verified}")
        if e.body:
            print(e.body)
        print()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    p_parse = sub.add_parser("parse", help="Parse a local text export and print entries")
    p_parse.add_argument("file", type=Path)
    p_parse.add_argument("--since", help="ISO date or datetime in Asia/Jerusalem (inclusive)")
    p_parse.add_argument("--json", action="store_true")
    p_parse.add_argument("--verify", action="store_true", help="Verify HMAC using LOG_HMAC_SECRET")

    p_fmt = sub.add_parser("format", help="Print a new signed entry (does not call Google)")
    p_fmt.add_argument("--author", required=True)
    p_fmt.add_argument("--body", help="Entry body (or use --body-file / stdin)")
    p_fmt.add_argument("--body-file", type=Path)
    p_fmt.add_argument("--sign", action="store_true", help="Sign with LOG_HMAC_SECRET")

    p_list = sub.add_parser("list", help="Read a Google Doc and print entries since a timestamp")
    p_list.add_argument("--since", help="ISO date or datetime (inclusive)")
    p_list.add_argument("--json", action="store_true")
    p_list.add_argument("--verify", action="store_true")

    p_app = sub.add_parser("append", help="Append a signed entry to a Google Doc")
    p_app.add_argument("--author", required=True)
    p_app.add_argument("--body")
    p_app.add_argument("--body-file", type=Path)
    p_app.add_argument("--sign", action="store_true")
    p_app.add_argument("--dry-run", action="store_true")

    args = p.parse_args()
    secret = os.environ.get("LOG_HMAC_SECRET") or None

    def body_from_args() -> str:
        if args.body is not None and args.body_file:
            raise SystemExit("use --body or --body-file, not both")
        if args.body_file:
            return args.body_file.read_text(encoding="utf-8")
        if args.body is not None:
            return args.body
        return sys.stdin.read()

    if args.cmd == "parse":
        text = args.file.read_text(encoding="utf-8")
        entries = parse_log(text)
        if args.since:
            entries = entries_since(entries, parse_since_arg(args.since))
        if args.json:
            rows = []
            for e in entries:
                row = asdict(e)
                row["iso"] = e.timestamp().isoformat()
                if args.verify:
                    row["sig_ok"] = verify_entry(e, secret or "")
                rows.append(row)
            json.dump(rows, sys.stdout, ensure_ascii=False, indent=2)
            sys.stdout.write("\n")
        else:
            _print_entries(entries, verify_secret=secret if args.verify else None)
        return 0

    if args.cmd == "format":
        text = format_entry(args.author, body_from_args(), secret=secret if args.sign else None)
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return 0

    document_id = os.environ.get("GOOGLE_DOCUMENT_ID", "").strip()

    if args.cmd == "list":
        if not document_id:
            raise SystemExit("Set GOOGLE_DOCUMENT_ID (see .env.example)")
        entries = parse_log(read_document_text(document_id))
        if args.since:
            entries = entries_since(entries, parse_since_arg(args.since))
        if args.json:
            rows = [dict(asdict(e), iso=e.timestamp().isoformat()) for e in entries]
            json.dump(rows, sys.stdout, ensure_ascii=False, indent=2)
            sys.stdout.write("\n")
        else:
            _print_entries(entries, verify_secret=secret if args.verify else None)
        return 0

    if args.cmd == "append":
        text = format_entry(args.author, body_from_args(), secret=secret if args.sign else None)
        if args.dry_run or not document_id:
            if not document_id and not args.dry_run:
                print("GOOGLE_DOCUMENT_ID is not set; printing the entry instead.", file=sys.stderr)
            sys.stdout.write(text if text.endswith("\n") else text + "\n")
            return 0
        append_to_document(document_id, text)
        print("appended")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
