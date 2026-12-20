"""Configuration and model factory for QuickBasket Support Copilot."""

import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter


def store_today() -> str:
    """Return the configured store date (YYYY-MM-DD) from environment or default."""
    load_dotenv()
    value = os.getenv("STORE_TODAY", "2026-12-21").strip()
    if not value:
        return "2026-12-21"
    return value


def get_model() -> BaseChatModel:
    """Create and return the configured chat model with retries and rate limiting."""
    load_dotenv()
    model_name = os.getenv("MODEL", "").strip()
    if not model_name:
        raise ValueError(
            "MODEL is missing. Set it in your .env file (e.g. groq:llama-3.3-70b-versatile or google_genai:gemini-3.1-flash-lite)."
        )

    if model_name.startswith("groq:"):
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if not api_key:
            raise ValueError(
                "GROQ_API_KEY is missing. Set it in your .env file or environment."
            )
    else:
        api_key = os.getenv("GOOGLE_API_KEY", "").strip()
        if not api_key:
            raise ValueError(
                "GOOGLE_API_KEY is missing. Set it in your .env file or environment."
            )

    rpm_raw = os.getenv("REQUESTS_PER_MINUTE", "6").strip()
    try:
        rpm = float(rpm_raw)
    except ValueError as exc:
        raise ValueError(f"REQUESTS_PER_MINUTE must be a number, got: {rpm_raw!r}") from exc

    if rpm <= 0:
        raise ValueError(f"REQUESTS_PER_MINUTE must be positive, got: {rpm}")

    rate_limiter = InMemoryRateLimiter(
        requests_per_second=rpm / 60.0,
        check_every_n_seconds=0.1,
        max_bucket_size=max(1, int(rpm)),
    )

    kwargs: dict[str, object] = {
        "max_retries": 3,
        "rate_limiter": rate_limiter,
    }
    if model_name.startswith("groq:") and "gpt-oss" in model_name:
        kwargs["reasoning_effort"] = "low"

    return init_chat_model(model_name, **kwargs)


if __name__ == "__main__":
    model = get_model()
    reply = model.invoke("Say hello from QuickBasket in one short sentence.")
    print(reply.content)
