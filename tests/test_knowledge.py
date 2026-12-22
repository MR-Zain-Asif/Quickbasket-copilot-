"""Offline unit tests for Feature 4: Help Center Knowledge Base (K1-K8)."""

from pathlib import Path

from langchain_core.documents import Document

from copilot.agent import build_agent
from copilot.knowledge import HelpSearch, build_index, load_help_pages, split_pages
from copilot.store import Store
from copilot.tickets import TicketDesk
from tests.fakes import FakeChatModel, fake_embeddings, memory_weaviate


def test_K1_load_help_pages_metadata() -> None:
    """K1-a: load_help_pages loads all 20 help files with file and title metadata."""
    pages = load_help_pages("data/help")
    assert len(pages) == 20
    assert pages[0].metadata["file"] == "01-about-quickbasket.md"
    assert pages[0].metadata["title"]
    for page in pages:
        assert page.metadata["file"].endswith(".md")
        assert page.metadata["title"]
        assert page.page_content.strip()


def test_K2_split_pages_headings_and_max_chars() -> None:
    """K2-a: split_pages splits at ## headings, sets source, and respects max_chars."""
    long_body = "QuickBasket delivers groceries fast. " * 40
    page = Document(
        page_content=f"# Refund policy\n\n## Fresh items\n{long_body}\n\n## Grocery items\n7 days return.",
        metadata={"file": "07-refund-policy.md", "title": "Refund policy"},
    )
    chunks = split_pages([page], max_chars=200)
    assert len(chunks) >= 3
    for chunk in chunks:
        assert len(chunk.page_content) <= 200
        assert chunk.metadata["file"] == "07-refund-policy.md"
        assert chunk.metadata["title"] == "Refund policy"
        assert chunk.metadata["heading"] in {"Fresh items", "Grocery items"}
        assert chunk.metadata["source"] == f"Refund policy › {chunk.metadata['heading']}"


def test_K2_split_pages_no_subheadings() -> None:
    """K2 edge: a page with no ## headings uses title as source and empty heading."""
    page = Document(
        page_content="# Office Orders\n\nContact support for bulk orders.",
        metadata={"file": "18-office.md", "title": "Office Orders"},
    )
    chunks = split_pages([page], max_chars=800)
    assert len(chunks) == 1
    assert chunks[0].metadata["heading"] == ""
    assert chunks[0].metadata["source"] == "Office Orders"


def test_K5_build_index_no_duplicates_on_rebuild() -> None:
    """K5-a: build_index returns page/chunk counts and rebuilding twice produces no duplicates."""
    client = memory_weaviate()
    emb = fake_embeddings()

    first = build_index(client, emb, collection="TestHelp", folder="data/help")
    second = build_index(client, emb, collection="TestHelp", folder="data/help")

    assert first["pages"] == 20
    assert first["chunks"] >= 20
    assert second == first
    assert len(client.collections["TestHelp"]) == first["chunks"]


def test_K6_search_returns_top_3_ordered(tmp_path: Path) -> None:
    """K6-a: HelpSearch returns at most 3 results ordered by descending score."""
    for i in range(5):
        (tmp_path / f"0{i+1}-doc.md").write_text(
            f"# Doc {i+1}\n\n## Section\nExact query phrase number {i+1}.",
            encoding="utf-8",
        )
    client = memory_weaviate()
    emb = fake_embeddings()
    build_index(client, emb, collection="Top3Test", folder=str(tmp_path))

    search = HelpSearch(client, emb, collection="Top3Test", min_score=0.0)
    res = search.search("Exact query phrase number 1.")

    assert res["error"] is None
    assert res["found"] is True
    assert 1 <= len(res["results"]) <= 3
    scores = [r["score"] for r in res["results"]]
    assert scores == sorted(scores, reverse=True)
    for item in res["results"]:
        assert {"text", "source", "file", "score"} <= set(item.keys())


def test_K7_search_below_min_score_returns_not_found(tmp_path: Path) -> None:
    """K7-a: when best score is below min_score, found is False and results is empty."""
    (tmp_path / "01-doc.md").write_text(
        "# Refund policy\n\n## Fresh\nFresh items have 1 day limit.",
        encoding="utf-8",
    )
    client = memory_weaviate()
    emb = fake_embeddings()
    build_index(client, emb, collection="CutoffTest", folder=str(tmp_path))

    search = HelpSearch(client, emb, collection="CutoffTest", min_score=0.99)
    res = search.search("completely unrelated topic xyzzy")

    assert res == {"found": False, "results": [], "error": None}


def test_K8_search_handles_client_error_gracefully() -> None:
    """K8-a: unreachable vector client returns found=False and clear error without crashing."""

    class BrokenClient:
        def is_ready(self) -> bool:
            raise ConnectionError("Weaviate unreachable")

    search = HelpSearch(BrokenClient(), fake_embeddings(), collection="Broken", min_score=0.6)
    res = search.search("refund policy")

    assert res["found"] is False
    assert res["results"] == []
    assert res["error"]


def test_K8_search_empty_query_returns_not_found() -> None:
    """K8 edge: empty query returns found=False without error."""
    client = memory_weaviate()
    emb = fake_embeddings()
    search = HelpSearch(client, emb, collection="EmptyTest", min_score=0.6)

    assert search.search("   ") == {"found": False, "results": [], "error": None}


def test_store_copilot_uses_rag_search_help(tmp_path: Path) -> None:
    """Main Store AI Copilot (build_agent) uses search_help when search is provided."""
    client = memory_weaviate()
    emb = fake_embeddings()
    build_index(client, emb, collection="StoreRagTest", folder="data/help")
    search = HelpSearch(client, emb, collection="StoreRagTest", min_score=0.0)

    model = FakeChatModel(
        responses=[
            {"tool": "search_help", "args": {"query": "delivery fee"}},
            "Delivery fee is Rs 150 (From: Delivery times and fees).",
        ]
    )
    agent = build_agent(model, Store(today="2026-12-21"), log_path=tmp_path / "log.jsonl", search=search)
    res = agent.invoke(
        {"messages": [{"role": "user", "content": "What is your delivery fee?"}]},
        config={"configurable": {"thread_id": "t1"}},
    )
    reply = str(res["messages"][-1].content)
    assert "Rs 150" in reply
    assert any(m.type == "tool" and m.name == "search_help" for m in res["messages"])


def test_store_copilot_auto_refund_and_ticket_desk(tmp_path: Path) -> None:
    """Main Store AI Copilot auto-pays <= Rs 1000 and creates TicketDesk ticket > Rs 1000."""
    store = Store(today="2026-12-21")
    desk = TicketDesk(":memory:")
    model = FakeChatModel(
        responses=[
            {"tool": "request_refund", "args": {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"}},
            "Refund of Rs 520 paid!",
            {"tool": "request_refund", "args": {"order_id": "QB-1001", "sku": "G-201", "reason": "damaged"}},
            "Refund review ticket created.",
        ]
    )
    agent = build_agent(model, store, log_path=tmp_path / "log.jsonl", desk=desk)

    r1 = agent.invoke(
        {"messages": [{"role": "user", "content": "Mera milk kharab tha, refund kar dein"}]},
        config={"configurable": {"thread_id": "t-auto"}},
    )
    assert "520" in str(r1["messages"][-1].content)
    assert len(store.list_refunds()) == 1
    assert desk.open_tickets() == []

    r2 = agent.invoke(
        {"messages": [{"role": "user", "content": "Refund G-201 please"}]},
        config={"configurable": {"thread_id": "t-ticket"}},
    )
    assert "ticket" in str(r2["messages"][-1].content).lower()
    assert len(desk.open_tickets()) == 1
    assert desk.open_tickets()[0]["reason"] == "refund_review"
    assert "roman urdu" in str(model.recorded_messages[0][0].content).lower()
