"""Structured ticket triage with deterministic safety/legal escalation rules (R19–R23)."""

import re
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from copilot.safety import mask_pii
from copilot.store import normalize_order_id

_ORDER_ID_SEARCH_RE = re.compile(r"#?\bqb[-\s]?\d{4}\b", re.IGNORECASE)

_SAFETY_RE = re.compile(
    r"\b(?:fire|smoke|sparks?|shock|burnt?|poison(?:ing)?|vomit(?:ing)?|sick|hospital|"
    r"aag|dhua+n|bima+r|ulti)\b",
    re.IGNORECASE,
)

_LEGAL_RE = re.compile(
    r"\b(?:lawyer|wakeel|court|police|legal|viral|social\s+media|facebook|tiktok)\b",
    re.IGNORECASE,
)


class TicketTriage(BaseModel):
    """Structured triage classification for a QuickBasket customer message (R19)."""

    category: Literal[
        "order_status",
        "refund",
        "delivery_problem",
        "product_question",
        "complaint",
        "other",
    ]
    priority: Literal["low", "normal", "high", "urgent"]
    language: Literal["english", "urdu", "roman_urdu", "mixed"]
    order_id: str | None = None
    summary: str
    needs_human: bool


def _extract_order_id(text: str) -> str | None:
    match = _ORDER_ID_SEARCH_RE.search(text)
    if not match:
        return None
    return normalize_order_id(match.group(0))


def apply_priority_rules(triage: TicketTriage, text: str) -> TicketTriage:
    """Apply deterministic R20–R23 rules and return a new TicketTriage."""
    order_id = normalize_order_id(triage.order_id) if triage.order_id else None
    if order_id is None:
        order_id = _extract_order_id(text)

    priority = triage.priority
    needs_human = triage.needs_human

    if _SAFETY_RE.search(text):
        priority = "urgent"
        needs_human = True
    elif _LEGAL_RE.search(text):
        if priority in ("low", "normal"):
            priority = "high"
        needs_human = True

    single_line = " ".join(mask_pii(triage.summary).splitlines()).strip()
    summary = single_line[:120]

    return triage.model_copy(
        update={
            "order_id": order_id,
            "priority": priority,
            "summary": summary,
            "needs_human": needs_human,
        }
    )


def triage_message(text: str, model: BaseChatModel) -> TicketTriage:
    """Classify a customer message using structured output and apply R20–R23 rules."""
    masked_text = mask_pii(text)
    structured_llm = model.with_structured_output(TicketTriage)
    messages = [
        SystemMessage(
            content=(
                "Classify the QuickBasket customer support message into TicketTriage. "
                "Keep summary to one short line (<=120 chars). "
                "Do not invent an order_id if none is mentioned."
            )
        ),
        HumanMessage(content=masked_text),
    ]
    raw = structured_llm.invoke(messages)
    return apply_priority_rules(raw, text)
