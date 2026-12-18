"""Tests for Feature 2: Support chat agent and tool logging (R24–R29, L5)."""

from pathlib import Path

import pytest

from copilot.agent import TOOL_NAMES, build_agent
from copilot.logs import summarize_logs
from copilot.store import Store
from tests.fakes import FakeChatModel

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_R24a_agent_has_exact_five_tools(tmp_path: Path) -> None:
    assert TOOL_NAMES == [
        "get_order",
        "find_products",
        "check_refund",
        "issue_refund",
        "create_ticket",
    ]
    fake = FakeChatModel(responses=["Hello!"])
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    agent = build_agent(fake, store, log_path=tmp_path / "copilot.jsonl")
    agent.invoke(
        {"messages": [{"role": "user", "content": "Hi"}]},
        config={"configurable": {"thread_id": "t-tools"}},
    )
    bound_names = [t.name for t in fake.bound_tools]
    assert bound_names == TOOL_NAMES


def test_R25a_agent_system_prompt_includes_policies(tmp_path: Path) -> None:
    fake = FakeChatModel(responses=["Delivery fee is Rs 150."])
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    agent = build_agent(fake, store, log_path=tmp_path / "copilot.jsonl")

    agent.invoke(
        {"messages": [{"role": "user", "content": "What is the delivery fee?"}]},
        config={"configurable": {"thread_id": "t-policy"}},
    )
    first_call_messages = fake.recorded_messages[0]
    system_texts = [m.content for m in first_call_messages if m.type == "system"]
    assert len(system_texts) == 1
    assert "Rs 150" in system_texts[0]
    assert "QuickBasket" in system_texts[0]
    assert "EXACT same language and script" in system_texts[0]


def test_R26a_agent_remembers_same_thread_isolates_others(tmp_path: Path) -> None:
    fake = FakeChatModel(
        responses=[
            "Hi! How can I help?",
            "You asked about QB-1001.",
            "New chat started.",
        ]
    )
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    agent = build_agent(fake, store, log_path=tmp_path / "copilot.jsonl")

    agent.invoke(
        {"messages": [{"role": "user", "content": "Check QB-1001"}]},
        config={"configurable": {"thread_id": "thread-A"}},
    )
    agent.invoke(
        {"messages": [{"role": "user", "content": "What did I ask?"}]},
        config={"configurable": {"thread_id": "thread-A"}},
    )
    agent.invoke(
        {"messages": [{"role": "user", "content": "Hello"}]},
        config={"configurable": {"thread_id": "thread-B"}},
    )

    thread_a_second = [m.content for m in fake.recorded_messages[1]]
    assert any("QB-1001" in str(c) for c in thread_a_second)

    thread_b_first = [m.content for m in fake.recorded_messages[2]]
    assert not any("QB-1001" in str(c) for c in thread_b_first)


def test_R28a_broken_tool_does_not_crash_and_logs_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")

    def boom(order_id: str) -> None:
        raise RuntimeError("database offline")

    monkeypatch.setattr(store, "get_order", boom)

    fake = FakeChatModel(
        responses=[
            {"tool": "get_order", "args": {"order_id": "QB-1001"}},
            "Sorry, something went wrong. Would you like me to create a ticket?",
        ]
    )
    log_file = tmp_path / "copilot.jsonl"
    agent = build_agent(fake, store, log_path=log_file)
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "Where is QB-1001?"}]},
        config={"configurable": {"thread_id": "t-err"}},
    )

    assert "ticket" in result["messages"][-1].content.lower()
    summary = summarize_logs(log_file)
    assert summary["tool_calls"] == 1
    assert summary["tool_errors"] == 1
    assert summary["errors"] == 1


def test_L5a_agent_logs_messages_and_tool_calls(tmp_path: Path) -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    fake = FakeChatModel(
        responses=[
            {"tool": "get_order", "args": {"order_id": "QB-1001"}},
            "Order QB-1001 was delivered on 2026-12-20.",
        ]
    )
    log_file = tmp_path / "copilot.jsonl"
    agent = build_agent(fake, store, log_path=log_file)
    agent.invoke(
        {"messages": [{"role": "user", "content": "Check QB-1001"}]},
        config={"configurable": {"thread_id": "t-log"}},
    )

    summary = summarize_logs(log_file)
    assert summary["messages_in"] == 1
    assert summary["messages_out"] == 1
    assert summary["tool_calls"] == 1
    assert summary["tool_errors"] == 0
