"""Tests for Bonus 1: Ticket triage (R19–R23)."""

import pytest
from pydantic import ValidationError

from copilot.triage import TicketTriage, apply_priority_rules, triage_message
from tests.fakes import FakeChatModel


def test_R19a_ticket_triage_schema_validation() -> None:
    t = TicketTriage(
        category="refund",
        priority="normal",
        language="english",
        summary="Milk was spoiled",
        needs_human=False,
    )
    assert t.order_id is None
    assert t.category == "refund"

    with pytest.raises(ValidationError):
        TicketTriage(
            category="invalid_cat",  # type: ignore[arg-type]
            priority="normal",
            language="english",
            summary="Bad",
            needs_human=False,
        )


def test_R19b_triage_message_calls_structured_output() -> None:
    scripted = TicketTriage(
        category="complaint",
        priority="low",
        language="english",
        order_id=None,
        summary="Kettle sparked",
        needs_human=False,
    )
    fake = FakeChatModel(responses=[scripted])
    result = triage_message("Kettle from qb1003 had sparks!", fake)

    assert len(fake.recorded_messages) == 1
    assert result.order_id == "QB-1003"
    assert result.priority == "urgent"
    assert result.needs_human is True


def test_R20a_extracts_order_id_from_message() -> None:
    base = TicketTriage(
        category="order_status",
        priority="normal",
        language="roman_urdu",
        order_id=None,
        summary="Order delayed",
        needs_human=False,
    )
    updated = apply_priority_rules(base, "Mera order #qb 1017 abhi tak nahi aaya")
    assert updated.order_id == "QB-1017"
    assert base.order_id is None  # returns a new TicketTriage


def test_R21a_safety_words_force_urgent_and_human() -> None:
    base = TicketTriage(
        category="complaint",
        priority="normal",
        language="mixed",
        summary="Heater issue",
        needs_human=False,
    )
    for msg in ("There was SMOKE from the plug", "Blender mein aag lag gayi"):
        res = apply_priority_rules(base, msg)
        assert res.priority == "urgent"
        assert res.needs_human is True

    # Whole-word check: 'fired' should NOT trigger 'fire'
    non_safety = apply_priority_rules(base, "I fired up the blender and it was slow")
    assert non_safety.priority == "normal"


def test_R22a_legal_words_upgrade_to_high_and_human() -> None:
    low = TicketTriage(
        category="complaint",
        priority="low",
        language="english",
        summary="Customer upset",
        needs_human=False,
    )
    res_legal = apply_priority_rules(low, "I will talk to my lawyer and post on social media")
    assert res_legal.priority == "high"
    assert res_legal.needs_human is True

    already_urgent = low.model_copy(update={"priority": "urgent"})
    res_urgent = apply_priority_rules(already_urgent, "Going to police and court")
    assert res_urgent.priority == "urgent"
    assert res_urgent.needs_human is True


def test_R23a_summary_single_line_max_120_chars() -> None:
    base = TicketTriage(
        category="other",
        priority="low",
        language="english",
        summary="Line one\nLine two " + ("x" * 150),
        needs_human=False,
    )
    res = apply_priority_rules(base, "Just a message")
    assert "\n" not in res.summary
    assert len(res.summary) == 120
