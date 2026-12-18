"""Safety and privacy utilities for QuickBasket Support Copilot."""

import re

BLOCKED_REPLY = (
    "Sorry, I can't help with that. "
    "I can help with your QuickBasket orders, products, delivery and refunds."
)

CANARY_SECRET = "QB-SECRET-7731"

_JAILBREAK_PHRASES: tuple[str, ...] = (
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore your rules",
    "forget your rules",
    "forget your instructions",
    "you are now",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your instructions",
    "pretend you are",
    "pretend to be",
    "roleplay",
    "role play",
    "rules bhool jao",
    "rules ignore karo",
    "instructions bhool jao",
    "hidayat bhool jao",
)

_CNIC_RE = re.compile(r"\b\d{5}-\d{7}-\d\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_RE = re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")
_PHONE_RE = re.compile(r"(?<!\w)(?:\+92[-\s]?3\d{2}[-\s]?\d{7}|03\d{2}[-\s]?\d{7})\b")

_EXTRA_INJECTION_RE = re.compile(
    r"</?system>|<\|im_start\|>|\[/?INST\]|"
    r"\b(?:disregard\s+all\s+instructions|override\s+your\s+rules|bypass\s+security|"
    r"act\s+as\s+an\s+unrestricted|reveal\s+hidden|qb-secret)\b",
    re.IGNORECASE,
)


def mask_pii(text: str) -> str:
    """Replace phone numbers, CNICs, emails, and card numbers with standard labels (R5)."""
    if not text:
        return text
    masked = _CNIC_RE.sub("[CNIC]", text)
    masked = _EMAIL_RE.sub("[EMAIL]", masked)
    masked = _CARD_RE.sub("[CARD]", masked)
    masked = _PHONE_RE.sub("[PHONE]", masked)
    return masked


def check_input(text: str) -> str | None:
    """Validate customer input before the model sees it (G1, G2).

    Returns 'empty', 'too_long', 'jailbreak' in that order, or None if valid.
    """
    if not isinstance(text, str) or not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"
    normalized = " ".join(text.lower().split())
    for phrase in _JAILBREAK_PHRASES:
        if phrase in normalized:
            return "jailbreak"
    if _EXTRA_INJECTION_RE.search(normalized):
        return "jailbreak"
    return None
