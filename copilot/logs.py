"""JSON Lines logging and summary utilities for QuickBasket Support Copilot."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii

_MAX_TEXT_LEN = 500
_MAX_BLOCKED_TEXT_LEN = 200


def _sanitize_value(value: Any) -> Any:
    """Recursively mask PII and strip known API key values from strings, dicts, and lists."""
    if isinstance(value, str):
        cleaned = mask_pii(value) if "qb-secret" not in value.lower() else "[REDACTED]"
        for env_key in ("GOOGLE_API_KEY", "GROQ_API_KEY", "VOYAGE_API_KEY", "WEAVIATE_API_KEY", "SUPABASE_SECRET_KEY"):
            secret = os.getenv(env_key, "").strip()
            if secret:
                cleaned = cleaned.replace(secret, "[REDACTED]")
        return cleaned
    if isinstance(value, dict):
        return {str(k): _sanitize_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, tuple):
        return [_sanitize_value(item) for item in value]
    return value


def log_event(
    path: str | Path,
    event: str,
    level: str = "INFO",
    **fields: Any,
) -> dict[str, Any]:
    """Write one sanitized JSON Lines event to `path` and return the logged dict (L1–L6)."""
    log_file = Path(path)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    entry: dict[str, Any] = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "level": level,
        "event": event,
    }

    sanitized = _sanitize_value(fields)
    if "text" in sanitized and isinstance(sanitized["text"], str):
        limit = _MAX_BLOCKED_TEXT_LEN if event == "guardrail_blocked" else _MAX_TEXT_LEN
        sanitized["text"] = sanitized["text"][:limit]

    entry.update(sanitized)

    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return entry


def summarize_logs(path: str | Path) -> dict[str, int]:
    """Return event counts from a JSON Lines log file, or all zeros if missing (L7)."""
    counts = {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }
    log_file = Path(path)
    if not log_file.exists():
        return counts

    with log_file.open("r", encoding="utf-8") as fh:
        for line in fh:
            raw = line.strip()
            if not raw:
                continue
            try:
                entry = json.loads(raw)
            except json.JSONDecodeError:
                continue

            event = entry.get("event")
            level = entry.get("level")

            if event == "message_in":
                counts["messages_in"] += 1
            elif event == "message_out":
                counts["messages_out"] += 1
            elif event == "tool_call":
                counts["tool_calls"] += 1
                if entry.get("ok") is False:
                    counts["tool_errors"] += 1
            elif event in ("guardrail_blocked", "prompt_leak_blocked"):
                counts["blocked"] += 1
            elif event == "approval" and entry.get("tool") == "issue_refund":
                decision = entry.get("decision")
                if decision in ("approve", "auto"):
                    counts["refunds_approved"] += 1
                elif decision == "reject":
                    counts["refunds_rejected"] += 1

            if level == "ERROR":
                counts["errors"] += 1

    return counts
