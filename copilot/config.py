"""Configuration and model factory for QuickBasket Support Copilot."""

import asyncio
from collections import deque
from collections.abc import Callable
import math
import os
from threading import Lock
import time
import sys
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import BaseRateLimiter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_voyageai import VoyageAIEmbeddings
import weaviate
from weaviate.classes.init import AdditionalConfig, Auth, Timeout


class ModelRateLimiter(BaseRateLimiter):
    """Share a rolling request quota across synchronous and asynchronous callers."""

    def __init__(self, rpm: float, clock: Callable[[], float] = time.monotonic) -> None:
        if not math.isfinite(rpm) or rpm <= 0:
            raise ValueError("REQUESTS_PER_MINUTE must be finite and positive.")
        self.capacity = max(1, int(rpm))
        self.window = max(60.0, 60.0 / rpm)
        self.clock = clock
        self.timestamps: deque[float] = deque()
        self.lock = Lock()

    def _reserve(self) -> float:
        with self.lock:
            now = self.clock()
            while self.timestamps and self.timestamps[0] + self.window <= now:
                self.timestamps.popleft()
            if len(self.timestamps) < self.capacity:
                self.timestamps.append(now)
                return 0.0
            return self.timestamps[0] + self.window - now

    def acquire(self, *, blocking: bool = True) -> bool:
        while delay := self._reserve():
            if not blocking:
                return False
            time.sleep(delay)
        return True

    async def aacquire(self, *, blocking: bool = True) -> bool:
        while delay := self._reserve():
            if not blocking:
                return False
            await asyncio.sleep(delay)
        return True


def help_search_settings() -> tuple[str, float]:
    load_dotenv()
    collection = os.getenv("WEAVIATE_COLLECTION", "QuickBasketHelp").strip() or "QuickBasketHelp"
    return collection, float(os.getenv("MIN_SCORE", "0.6").strip() or "0.6")


def checkpoint_database_url() -> str:
    load_dotenv()
    return os.getenv("CHECKPOINT_DATABASE_URL", "").strip()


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

    rate_limiter = ModelRateLimiter(rpm)

    kwargs: dict[str, object] = {
        "max_retries": 3,
        "rate_limiter": rate_limiter,
    }
    if model_name.startswith("groq:") and "gpt-oss" in model_name:
        kwargs["reasoning_effort"] = "low"

    return init_chat_model(model_name, **kwargs)


def get_embeddings() -> Embeddings:
    """Create and return the configured embedding model (Voyage AI or Gemini)."""
    load_dotenv()
    model_name = os.getenv("EMBEDDING_MODEL", "voyage-3-lite").strip()
    if not model_name:
        raise ValueError("EMBEDDING_MODEL is missing. Set it in your .env file.")

    dim_raw = os.getenv("EMBEDDING_DIM", "512").strip()
    try:
        dim = int(dim_raw)
    except ValueError as exc:
        raise ValueError(f"EMBEDDING_DIM must be an integer, got: {dim_raw!r}") from exc
    if dim <= 0:
        raise ValueError(f"EMBEDDING_DIM must be positive, got: {dim}")

    clean_name = model_name.removeprefix("voyage:")
    if model_name.startswith("voyage:") or clean_name.startswith("voyage"):
        voyage_key = os.getenv("VOYAGE_API_KEY", "").strip()
        if not voyage_key:
            raise ValueError(
                "VOYAGE_API_KEY is missing. Set it in your .env file or environment."
            )
        return VoyageAIEmbeddings(model=clean_name)

    api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "GOOGLE_API_KEY is missing. Set it in your .env file or environment."
        )

    return GoogleGenerativeAIEmbeddings(
        model=model_name,
        output_dimensionality=dim,
    )


def get_vector_client() -> weaviate.WeaviateClient:
    """Connect to Weaviate Cloud using WEAVIATE_URL and WEAVIATE_API_KEY."""
    load_dotenv()
    url = os.getenv("WEAVIATE_URL", "").strip()
    if not url:
        raise ValueError(
            "WEAVIATE_URL is missing. Set your Weaviate Cloud cluster URL in .env."
        )

    api_key = os.getenv("WEAVIATE_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "WEAVIATE_API_KEY is missing. Set your Weaviate Cloud API key in .env."
        )

    return weaviate.connect_to_weaviate_cloud(
        cluster_url=url,
        auth_credentials=Auth.api_key(api_key),
        skip_init_checks=True,
        additional_config=AdditionalConfig(timeout=Timeout(init=5, query=8, insert=15)),
    )


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "rag":
        emb = get_embeddings()
        vec = emb.embed_query("QuickBasket help center test")
        print(f"Embedding length: {len(vec)}")
        client = get_vector_client()
        try:
            if client.is_ready():
                print("Weaviate OK")
            else:
                print("Weaviate not ready")
        finally:
            client.close()
    else:
        model = get_model()
        reply = model.invoke("Say hello from QuickBasket in one short sentence.")
        print(reply.content)
