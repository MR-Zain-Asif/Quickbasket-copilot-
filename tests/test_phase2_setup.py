"""Offline setup tests for Phase 2 (P1-P7)."""

import json
from pathlib import Path

import pytest

from copilot import config
from tests.fakes import fake_embeddings, memory_weaviate


def test_P1_packages_importable() -> None:
    """P1-a: Phase 2 packages are installed and importable."""
    import httpx
    import langchain_text_splitters
    import langchain_weaviate
    import weaviate

    assert httpx is not None
    assert langchain_text_splitters is not None
    assert langchain_weaviate is not None
    assert weaviate is not None


def test_P3_config_embeddings_and_weaviate_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    """P3-a, P3-b: get_embeddings and get_vector_client validate required env settings."""
    monkeypatch.setattr(config, "load_dotenv", lambda: None)

    monkeypatch.delenv("VOYAGE_API_KEY", raising=False)
    monkeypatch.setenv("EMBEDDING_MODEL", "voyage-3-lite")
    with pytest.raises(ValueError, match="VOYAGE_API_KEY"):
        config.get_embeddings()

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        config.get_embeddings()

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setenv("EMBEDDING_DIM", "not-an-int")
    with pytest.raises(ValueError, match="EMBEDDING_DIM"):
        config.get_embeddings()

    monkeypatch.delenv("WEAVIATE_URL", raising=False)
    monkeypatch.delenv("WEAVIATE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="WEAVIATE_URL"):
        config.get_vector_client()

    monkeypatch.setenv("WEAVIATE_URL", "https://example.weaviate.network")
    monkeypatch.delenv("WEAVIATE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="WEAVIATE_API_KEY"):
        config.get_vector_client()


def test_P4_fake_embeddings_and_memory_weaviate() -> None:
    """P4-a: fake_embeddings and memory_weaviate work offline without network."""
    emb = fake_embeddings()
    vec1 = emb.embed_query("refund policy")
    vec2 = emb.embed_query("refund policy")
    vec3 = emb.embed_query("delivery areas")

    assert len(vec1) == 64
    assert vec1 == vec2
    assert vec1 != vec3

    client = memory_weaviate()
    assert client is not None
    assert client.is_ready() is True


def test_P5_phase2_data_loads() -> None:
    """P5-a: Phase 2 customers.json and 20 help pages exist and load cleanly."""
    customers_path = Path("data/customers.json")
    assert customers_path.exists()
    customers = json.loads(customers_path.read_text(encoding="utf-8"))
    assert len(customers) >= 1

    help_files = sorted(Path("data/help").glob("*.md"))
    assert len(help_files) == 20
