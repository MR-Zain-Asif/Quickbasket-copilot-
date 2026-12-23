"""Tests for Feature 11: animated white UI and new logo (frontend markers)."""

from pathlib import Path

from fastapi.testclient import TestClient

from copilot.api import create_app
from copilot.store import Store
from tests.fakes import FakeChatModel

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _html(tmp_path: Path) -> str:
    fake = FakeChatModel(responses=[])
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    client = TestClient(create_app(model=fake, store=store, log_path=tmp_path / "copilot.jsonl"))
    return client.get("/").text


def test_UIA1_new_logo_and_favicon(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert "function qbLogo(" in html
    assert 'class="qb-logo' in html
    assert 'rel="icon"' in html
    assert 'id="splash"' in html


def test_UIA2_animated_auth(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert 'id="authTabIndicator"' in html
    assert "@keyframes qb-shake" in html
    assert "auth-stage" in html


def test_UIA3_store_cards_animate_once_and_fly_to_cart(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert "lastGridKey" in html
    assert "function flyToCart(" in html
    assert "@keyframes qb-rise" in html


def test_UIA4_staff_admin_white_and_kpi_countup(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert "function countUp(" in html
    assert "portal-hero" in html
    assert "linear-gradient(120deg,#0f172a" not in html
    assert "linear-gradient(120deg,#1e293b" not in html


def test_UIA5_reduced_motion(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert "prefers-reduced-motion: reduce" in html


def test_UIA6_safety_kept(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert "DOMPurify.sanitize" in html
    assert 'aria-live="polite"' in html
    assert "GROQ_API_KEY" not in html
    assert "GOOGLE_API_KEY" not in html


def test_UIA7_local_product_images_served(tmp_path: Path) -> None:
    fake = FakeChatModel(responses=[])
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    client = TestClient(create_app(model=fake, store=store, log_path=tmp_path / "copilot.jsonl"))

    for name in ("F-101.jpg", "auth-market.jpg", "hero-produce.jpg"):
        r = client.get(f"/images/{name}")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("image/jpeg")
        assert len(r.content) > 2000

    assert client.get("/images/missing.jpg").status_code == 404


def test_UIA8_per_tab_session_storage_only(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert "localStorage.getItem('qb_token')" not in html
    assert "localStorage.setItem('qb_token'" not in html
    assert "localStorage.getItem('qb_refresh_token')" not in html
    assert "sessionStorage.getItem('qb_token')" in html


def test_UIA9_all_product_images_present_and_nonempty(tmp_path: Path) -> None:
    import json
    products = json.loads((DATA_DIR / "products.json").read_text(encoding="utf-8"))
    img_dir = Path(__file__).resolve().parent.parent / "frontend" / "images"
    for p in products:
        img = img_dir / f"{p['sku']}.jpg"
        assert img.exists(), f"Missing image for {p['sku']}"
        assert img.stat().st_size > 10_000, f"Image too small for {p['sku']}"


def test_UIA10_product_detail_modal_and_descriptions(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert 'id="productDetailModal"' in html
    assert "function openProductDetail(" in html
    assert "PRODUCT_DETAILS" in html
    assert "F-101" in html and "E-405" in html


def test_UIA11_copilot_old_chats_window(tmp_path: Path) -> None:
    html = _html(tmp_path)
    assert 'id="chatHistoryPane"' in html
    assert 'id="chatHistoryList"' in html
    assert 'id="chatHistorySearch"' in html
    assert 'class="copilot-shell"' in html
    assert 'class="cp-starters"' in html
    assert "cp-tools-details" in html
    assert "cp-copy-btn" in html
    assert '<textarea id="chatInput"' in html
    assert "function startNewChat(" in html
    assert "function loadChatThread(" in html
    assert "function deleteChatThread(" in html
