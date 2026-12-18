"""Setup tests (S7): data files, fake model in create_agent, and environment settings."""

import json
from pathlib import Path

import pytest
from langchain.agents import create_agent
from langchain_core.tools import tool

from copilot.config import get_model, store_today
from tests.fakes import FakeChatModel


def test_S7a_data_files_load() -> None:
    """Data files exist and contain 25 orders and 20 products."""
    data_dir = Path(__file__).resolve().parent.parent / "data"
    orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((data_dir / "products.json").read_text(encoding="utf-8"))
    policies = (data_dir / "policies.md").read_text(encoding="utf-8")

    assert len(orders) == 25
    assert len(products) == 20
    assert "QuickBasket" in policies


def test_S7b_fake_model_works_inside_create_agent() -> None:
    """FakeChatModel works with LangChain create_agent and calls a tool."""
    called_with: list[str] = []

    @tool
    def echo_order(order_id: str) -> str:
        """Echo an order ID for testing."""
        called_with.append(order_id)
        return f"Order {order_id} found"

    fake = FakeChatModel(
        responses=[
            {"tool": "echo_order", "args": {"order_id": "QB-1001"}},
            "Your order QB-1001 was found.",
        ]
    )
    agent = create_agent(model=fake, tools=[echo_order])
    result = agent.invoke({"messages": [{"role": "user", "content": "Check QB-1001"}]})

    assert called_with == ["QB-1001"]
    assert len(fake.recorded_messages) == 2
    assert "QB-1001" in result["messages"][-1].content


def test_S7c_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings are read from environment variables and missing keys fail clearly."""
    monkeypatch.setattr("copilot.config.load_dotenv", lambda: False)
    monkeypatch.setenv("STORE_TODAY", "2026-12-25")
    assert store_today() == "2026-12-25"

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("MODEL", "google_genai:gemini-3.1-flash-lite")
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        get_model()

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.delenv("MODEL", raising=False)
    with pytest.raises(ValueError, match="MODEL"):
        get_model()

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("MODEL", "groq:llama-3.3-70b-versatile")
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        get_model()
