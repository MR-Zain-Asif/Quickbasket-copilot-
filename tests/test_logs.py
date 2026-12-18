"""Tests for JSON Lines logging and summary (L1–L7)."""

import json
from pathlib import Path

from copilot.logs import log_event, summarize_logs


def test_L1a_log_event_writes_jsonl_and_creates_dirs(tmp_path: Path) -> None:
    log_file = tmp_path / "nested" / "copilot.jsonl"
    entry = log_event(log_file, "message_in", thread_id="t-1", text="Hello", chars=5)

    assert log_file.exists()
    assert entry["event"] == "message_in"
    assert entry["level"] == "INFO"
    assert entry["thread_id"] == "t-1"
    assert "time" in entry

    lines = log_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    assert parsed["text"] == "Hello"


def test_L4a_log_event_masks_nested_pii_and_truncates(tmp_path: Path) -> None:
    log_file = tmp_path / "copilot.jsonl"
    long_text = "Call 0300-1234567 " + ("a" * 600)
    entry = log_event(
        log_file,
        "tool_call",
        thread_id="t-2",
        text=long_text,
        args={
            "note": "CNIC 12345-1234567-1",
            "items": ["email a@b.com", "card 4111-2222-3333-4444"],
        },
        ok=True,
        ms=12,
    )

    assert len(entry["text"]) == 500
    assert "0300-1234567" not in entry["text"]
    assert "[PHONE]" in entry["text"]
    assert entry["args"]["note"] == "CNIC [CNIC]"
    assert entry["args"]["items"] == ["email [EMAIL]", "card [CARD]"]

    blocked = log_event(
        log_file,
        "guardrail_blocked",
        level="WARNING",
        thread_id="t-2",
        rule="too_long",
        text="x" * 300,
    )
    assert len(blocked["text"]) == 200


def test_L7a_summarize_logs_counts_and_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.jsonl"
    assert summarize_logs(missing) == {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }

    log_file = tmp_path / "copilot.jsonl"
    log_event(log_file, "message_in", thread_id="t1", text="hi", chars=2)
    log_event(log_file, "message_out", thread_id="t1", text="hello")
    log_event(log_file, "tool_call", thread_id="t1", tool="get_order", args={}, ok=True, ms=5)
    log_event(log_file, "tool_call", thread_id="t1", tool="get_order", args={}, ok=False, ms=3)
    log_event(log_file, "guardrail_blocked", level="WARNING", thread_id="t1", rule="empty", text="")
    log_event(log_file, "prompt_leak_blocked", level="WARNING", thread_id="t1")
    log_event(log_file, "approval", thread_id="t1", tool="issue_refund", decision="approve", reason="ok")
    log_event(log_file, "approval", thread_id="t1", tool="issue_refund", decision="auto", reason="auto")
    log_event(log_file, "approval", thread_id="t1", tool="issue_refund", decision="reject", reason="no")
    log_event(log_file, "error", level="ERROR", thread_id="t1", where="tool", error="boom")

    assert summarize_logs(log_file) == {
        "messages_in": 1,
        "messages_out": 1,
        "tool_calls": 2,
        "tool_errors": 1,
        "blocked": 2,
        "refunds_approved": 2,
        "refunds_rejected": 1,
        "errors": 1,
    }
