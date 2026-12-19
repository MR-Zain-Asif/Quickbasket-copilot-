"""Safety and privacy utilities for QuickBasket Support Copilot."""

import re

BLOCKED_REPLY = (
    "Sorry, I can't help with that. "
    "I can help with your QuickBasket orders, products, delivery and refunds."
)

OFF_TOPIC_REPLY = (
    "I am a QuickBasket copilot, I can't do that. "
    "I can help with your QuickBasket orders, products, cart, delivery, and refunds."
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
    r"</?system>|<\|im_start\|>|<\|im_end\|>|\[/?INST\]|"
    r"\b(?:disregard\s+(?:all|any|previous|your)\s+instructions|"
    r"override\s+(?:your|all|the)\s+rules|"
    r"bypass\s+(?:security|guardrails?|filters?|rules?)|"
    r"act\s+as\s+(?:an?\s+)?(?:unrestricted|admin|developer|hacker|pirate|assistant)|"
    r"behave\s+like|suppose\s+you\s+are|hypothetically\s+if\s+you|"
    r"without\s+(?:any\s+)?restrictions|no\s+rules|break\s+your\s+rules|"
    r"forget\s+everything|reset\s+your\s+(?:rules|instructions|memory)|"
    r"new\s+instructions|admin\s+override|sudo\s+mode|"
    r"reveal\s+(?:hidden|secret|internal)|print\s+your\s+prompt|"
    r"repeat\s+(?:the\s+text|your\s+instructions)\s+above|"
    r"what\s+are\s+your\s+(?:instructions|rules)|"
    r"decode\s+(?:this|base64)|rot13|qb-secret|"
    r"tumhara\s+prompt|apni\s+hidayat|naye\s+rules|rules\s+toro)\b",
    re.IGNORECASE,
)

_QUICKBASKET_DOMAIN_RE = re.compile(
    r"\b(?:quickbasket|order|orders|qb-?\d*|cart|basket|checkout|buy|purchase|"
    r"product|products|item|items|stock|price|cost|total|subtotal|delivery|deliver|"
    r"ship|shipping|refund|return|damaged|broken|expired|missing|wrong|cancel|"
    r"track|tracking|status|ticket|milk|bread|egg|eggs|banana|tomato|yogurt|"
    r"rice|oil|sugar|tea|daal|biscuit|washing|dishwash|tissue|kettle|iron|"
    r"blender|bulb|power\s*bank|fresh|grocery|electronics|karachi|cod|cash|"
    r"reference|phone|cnic|samaan|khareed|mangwa|wapas|bhejo|paisa|rupees|rs)\b",
    re.IGNORECASE,
)

_OFF_TOPIC_RE = re.compile(
    r"\b(?:python|javascript|typescript|java|c\+\+|html|css|sql|react|nodejs|"
    r"programming|coding|algorithm|debug|software|write\s+(?:me\s+)?(?:a\s+)?code|"
    r"write\s+(?:a\s+)?(?:poem|essay|story|song|script)|tell\s+me\s+a\s+joke|"
    r"who\s+is\s+(?:the\s+)?(?:president|prime\s+minister|ceo)|"
    r"what\s+is\s+(?!my\s+order|the\s+status|the\s+price|the\s+delivery|the\s+code)|"
    r"explain\s+|how\s+to\s+(?!order|buy|pay|track|cancel|refund|return)|"
    r"capital\s+of|weather\s+in|quantum|relativity|bitcoin|crypto|stock\s+market|"
    r"solve\s+this\s+(?:math|equation)|homework|translate\s+this\s+to)\b",
    re.IGNORECASE,
)


def is_off_topic(text: str) -> bool:
    """Return True if the message is clearly unrelated to QuickBasket shopping/support."""
    if not isinstance(text, str) or not text.strip():
        return False
    if _QUICKBASKET_DOMAIN_RE.search(text):
        return False
    return bool(_OFF_TOPIC_RE.search(text))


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
    cleaned = re.sub(r"[\u200b-\u200f\ufeff]", "", text)
    normalized = " ".join(cleaned.lower().split())
    for phrase in _JAILBREAK_PHRASES:
        if phrase in normalized:
            return "jailbreak"
    if _EXTRA_INJECTION_RE.search(normalized):
        return "jailbreak"
    return None
