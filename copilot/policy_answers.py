"""Fast answers for clear, public help questions."""
import re
from functools import lru_cache
from pathlib import Path

HELP_DIR = Path(__file__).resolve().parent.parent / "data" / "help"


@lru_cache(maxsize=16)
def _help_text(filename: str) -> str:
    return (HELP_DIR / filename).read_text(encoding="utf-8").strip()


def policy_answer(message: str) -> str | None:
    """Return verified help text only for a clear public topic."""
    text = " ".join(message.lower().split())
    if re.search(r"\b(my|mine|mera|meri|mere|refund me|refund spoiled|give me|i want|i need|can i get|order\s*#?qb|qb[- ]?\d{4})\b", text):
        return None
    if re.search(r"\b(refund|return policy|return policies)\b", text):
        filename = "07-refund-policy.md"
    elif re.search(r"\b(delivery fee|delivery charge|shipping fee)\b", text):
        filename = "03-delivery-times-and-fees.md"
    elif re.search(r"\b(support hours|support available|support open|customer service hours)\b", text):
        filename = "16-support-hours-and-contact.md"
    elif re.search(r"\b(delivery areas|deliver to|delivery location)\b", text):
        filename = "02-delivery-areas.md"
    elif re.search(r"\b(payment methods|how can i pay|cash on delivery|card on delivery)\b", text):
        filename = "06-payment-methods.md"
    elif re.search(r"\b(promo code|promo codes)\b", text):
        filename = "15-promo-codes.md"
    elif re.search(r"\b(warranty|warranties)\b", text):
        filename = "11-electronics-warranty.md"
    else:
        return None
    return f"{_help_text(filename)}\n\nSource: QuickBasket Help Center ({filename})"
