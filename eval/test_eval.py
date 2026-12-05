"""Small labeled eval set for the SMS digest and the shared-doc parser.

These are fixtures for quality checks, not a substitute for the Grok Bot
prompt. A tiny keyword baseline is included only as a smoke test; the
real digest is written by the Bot.

Run from the repo root:

    pip install pytest
    python3 -m pytest -q eval sms-digest agent-to-agent-doc-bridge
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sms-digest"))
sys.path.insert(0, str(ROOT / "agent-to-agent-doc-bridge"))

import log_bridge  # noqa: E402
import parse_sms  # noqa: E402

SMS_CASES = json.loads((Path(__file__).parent / "sms_digest_cases.json").read_text(encoding="utf-8"))
DOC_CASES = json.loads((Path(__file__).parent / "doc_bridge_cases.json").read_text(encoding="utf-8"))

# Deterministic smoke baseline, not the Bot. Hebrew and English appointment /
# delivery / payment cues vs OTP and marketing.
ACTION_CUES = (
    "appointment", "package", "payment", "תור", "חבילה", "תשלום", "תזכורת",
)


def baseline_needs_action(case: dict) -> bool:
    if case.get("otp_should_mask") or case.get("direction") == "sent":
        return False
    body = case["body"].lower()
    return any(cue in case["body"] or cue in body for cue in ACTION_CUES)


@pytest.mark.parametrize("case", SMS_CASES, ids=lambda c: c["id"])
def test_sms_case_has_label(case):
    assert case["label"] in {"needs_action", "ignore"}
    assert case["body"].strip()
    assert case["why"].strip()


@pytest.mark.parametrize("case", [c for c in SMS_CASES if c.get("otp_should_mask")], ids=lambda c: c["id"])
def test_sms_otp_is_masked_and_ignored(case):
    masked, changed = parse_sms.mask_otp(case["body"])
    assert changed
    assert "[CODE]" in masked
    assert "123456" not in masked
    assert "482913" not in masked
    assert case["label"] == "ignore"


@pytest.mark.parametrize("case", SMS_CASES, ids=lambda c: c["id"])
def test_sms_keyword_baseline_matches_label(case):
    assert baseline_needs_action(case) == (case["label"] == "needs_action")


@pytest.mark.parametrize("case", DOC_CASES, ids=lambda c: c["id"])
def test_doc_bridge_case(case):
    if case["expect"] == "refuse_secret":
        reasons = log_bridge.secret_reasons(case["body"])
        assert case["reason"] in reasons
        with pytest.raises(ValueError):
            log_bridge.format_entry(case["author"], case["body"])
        return
    text = log_bridge.format_entry(
        case["author"],
        case["body"],
        when=datetime(2026, 12, 5, 21, 0),
    )
    entries = log_bridge.parse_log("## יומן\n\n" + text)
    assert len(entries) == 1
    assert entries[0].author == case["author"]
    assert entries[0].body == case["body"]


def test_eval_files_are_synthetic():
    blob = json.dumps(SMS_CASES + DOC_CASES)
    assert "@gmail.com" not in blob
    assert "docs.google.com" not in blob
