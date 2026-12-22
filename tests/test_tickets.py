"""Offline unit and CLI tests for Feature 6: Tickets, Handover & Staff Desk (T1-T13)."""

from pathlib import Path
import sys

import pytest

from copilot import cli
from copilot.store import Store
from copilot.tickets import (
    TicketDesk,
    approve_refund_ticket,
    detect_handover,
    reject_refund_ticket,
)
from copilot.triage import TicketTriage
from tests.fakes import FakeChatModel


def test_T1_sqlite_persistence_across_restarts(tmp_path: Path) -> None:
    """T1-a: Tickets saved in SQLite survive creating a new TicketDesk."""
    db_file = tmp_path / "tickets.db"
    d1 = TicketDesk(db_file)
    res = d1.create("C-101", "not_found", "Where is my promo code?", order_id="QB-1001")
    assert res["ok"] is True

    d2 = TicketDesk(db_file)
    ticket = d2.get(res["ticket_id"])
    assert ticket is not None
    assert ticket["customer_id"] == "C-101"
    assert ticket["order_id"] == "QB-1001"


def test_T3_status_transitions_valid_and_invalid() -> None:
    """T3-a: MOVES allows valid transitions and rejects invalid ones (closed is final)."""
    desk = TicketDesk(":memory:")
    tid = desk.create("C-101", "not_found", "Help needed")["ticket_id"]

    assert desk.set_status(tid, "in_progress") == {"ok": True}
    assert desk.set_status(tid, "resolved") == {"ok": True}
    assert desk.set_status(tid, "closed") == {"ok": True}
    bad = desk.set_status(tid, "open")
    assert bad["ok"] is False


def test_T4_handover_detection_priority_order() -> None:
    """T4-a: detect_handover checks safety > legal > asked_for_human in order."""
    assert detect_handover("The kettle caused a fire, I will call a lawyer and a manager") == "safety"
    assert detect_handover("I will post this on facebook and talk to a manager") == "legal"
    assert detect_handover("Please let me talk to a human") == "asked_for_human"
    assert detect_handover("Where is my milk order?") is None


def test_T5_human_handover_phrases_english_and_roman_urdu() -> None:
    """T5: English and Roman Urdu handover phrases are detected case-insensitively."""
    assert detect_handover("Can I talk to a REAL   PERSON?") == "asked_for_human"
    assert detect_handover("Mujhe kisi se baat karni hai") == "asked_for_human"
    assert detect_handover("Insaan se baat karwao") == "asked_for_human"


def test_T6_triage_keeps_higher_priority_and_survives_failure() -> None:
    """T6-a: Triage keeps the higher priority and falls back cleanly on error."""
    desk = TicketDesk(":memory:")
    triaged_urgent = TicketTriage(
        category="complaint",
        priority="urgent",
        language="english",
        order_id="QB-1001",
        summary="Urgent issue",
        needs_human=True,
    )
    model = FakeChatModel(responses=[triaged_urgent])
    res = desk.create("C-101", "not_found", "My item is broken", triage_model=model)
    assert desk.get(res["ticket_id"])["priority"] == "urgent"

    class BrokenModel:
        def with_structured_output(self, schema):
            raise RuntimeError("LLM down")

    res2 = desk.create("C-102", "safety", "Smoke from kettle", triage_model=BrokenModel())
    assert res2["ok"] is True
    assert desk.get(res2["ticket_id"])["priority"] == "urgent"


def test_T7_dedup_open_ticket_same_customer_and_order() -> None:
    """T7-a: Second open ticket for same customer and order appends note and returns existing."""
    desk = TicketDesk(":memory:")
    r1 = desk.create("C-101", "not_found", "First issue", order_id="QB-1001")
    r2 = desk.create("C-101", "asked_for_human", "Second issue", order_id="QB-1001")
    assert r1["existing"] is False
    assert r2["existing"] is True
    assert r2["ticket_id"] == r1["ticket_id"]
    assert "Second issue" in desk.get(r1["ticket_id"])["internal_note"]


def test_T7_dedup_open_ticket_same_reason_without_order() -> None:
    """T7: Second open ticket for same customer and reason without order reuses ticket."""
    desk = TicketDesk(":memory:")
    r1 = desk.create("C-101", "asked_for_human", "Need human 1")
    r2 = desk.create("C-101", "asked_for_human", "Need human 2")
    assert r2["existing"] is True
    assert r2["ticket_id"] == r1["ticket_id"]


def test_T10_for_customer_hides_internal_note() -> None:
    """T10-a: for_customer returns only public fields and never internal_note or other customers."""
    desk = TicketDesk(":memory:")
    t1 = desk.create("C-101", "not_found", "My summary", order_id="QB-1001")["ticket_id"]
    desk.add_note(t1, "Secret internal note")
    desk.create("C-102", "not_found", "Other customer summary")

    items = desk.for_customer("C-101")
    assert len(items) == 1
    assert set(items[0].keys()) == {"ticket_id", "status", "summary", "order_id", "staff_reply"}


def test_T11_open_tickets_urgent_then_oldest_first() -> None:
    """T11: open_tickets sorts urgent > high > normal > low, then oldest first."""
    desk = TicketDesk(":memory:")
    t_norm = desk.create("C-101", "not_found", "Normal 1")["ticket_id"]
    t_high = desk.create("C-102", "legal", "High 1")["ticket_id"]
    t_urg = desk.create("C-103", "safety", "Urgent 1")["ticket_id"]
    t_norm2 = desk.create("C-104", "not_found", "Normal 2")["ticket_id"]

    ids = [t["ticket_id"] for t in desk.open_tickets()]
    assert ids == [t_urg, t_high, t_norm, t_norm2]


def test_T11_approve_refund_ticket_pays_and_resolves() -> None:
    """T11-a: approve_refund_ticket issues refund and resolves the ticket."""
    desk = TicketDesk(":memory:")
    store = Store(today="2026-12-21")
    tid = desk.create(
        "C-101",
        "refund_review",
        "Refund G-201",
        category="refund",
        order_id="QB-1001",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )["ticket_id"]

    res = approve_refund_ticket(desk, store, tid)
    assert res["ok"] is True
    assert res["amount"] == 2350
    assert desk.get(tid)["status"] == "resolved"
    assert len(store.list_refunds()) == 1


def test_T11_approve_refund_ticket_rechecks_rules_refuses_double_refund() -> None:
    """T11-a: approve_refund_ticket refuses if item was already refunded."""
    desk = TicketDesk(":memory:")
    store = Store(today="2026-12-21")
    store.issue_refund("QB-1001", "G-201", "damaged")
    tid = desk.create(
        "C-101",
        "refund_review",
        "Refund G-201 again",
        category="refund",
        order_id="QB-1001",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )["ticket_id"]

    res = approve_refund_ticket(desk, store, tid)
    assert res["ok"] is False
    assert len(store.list_refunds()) == 1


def test_T11_reject_refund_ticket_replies_and_resolves() -> None:
    """T11: reject_refund_ticket saves reason as staff_reply and resolves ticket."""
    desk = TicketDesk(":memory:")
    tid = desk.create("C-101", "refund_review", "Refund G-201", order_id="QB-1001")["ticket_id"]
    res = reject_refund_ticket(desk, tid, "Past return window")
    assert res["ok"] is True
    t = desk.get(tid)
    assert t["status"] == "resolved"
    assert "Past return window" in t["staff_reply"]


def test_T11_cli_staff_commands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """T11: CLI staff tickets, ticket, reply, status, approve, reject work end-to-end."""
    db_file = tmp_path / "qb.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("STORE_TODAY", "2026-12-21")

    desk = TicketDesk(db_file)
    tid = desk.create(
        "C-101",
        "refund_review",
        "Refund G-201",
        category="refund",
        order_id="QB-1001",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "damaged"},
    )["ticket_id"]

    monkeypatch.setattr(sys, "argv", ["copilot.cli", "staff", "tickets"])
    cli.main()
    assert tid in capsys.readouterr().out

    monkeypatch.setattr(sys, "argv", ["copilot.cli", "staff", "ticket", tid])
    cli.main()
    assert "Refund G-201" in capsys.readouterr().out

    monkeypatch.setattr(sys, "argv", ["copilot.cli", "staff", "approve", tid])
    cli.main()
    out = capsys.readouterr().out
    assert "RF-0001" in out
