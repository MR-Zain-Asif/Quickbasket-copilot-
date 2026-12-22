"""Configuration and model factory for QuickBasket Support Copilot."""

import os
import sys
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_voyageai import VoyageAIEmbeddings
import weaviate
from weaviate.classes.init import AdditionalConfig, Auth, Timeout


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
