"""Tests for Feature 1: Store tools and privacy (R1–R18)."""

import json
from pathlib import Path

from copilot.safety import mask_pii
from copilot.store import Store, normalize_order_id

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_R1a_normalize_valid_order_ids() -> None:
    assert normalize_order_id("QB-1001") == "QB-1001"
    assert normalize_order_id("qb1001") == "QB-1001"
    assert normalize_order_id("QB 1001") == "QB-1001"
    assert normalize_order_id("#qb-1001") == "QB-1001"
    assert normalize_order_id("  #QB 1001  ") == "QB-1001"


def test_R1b_reject_invalid_order_ids() -> None:
    assert normalize_order_id("QB-101") is None
    assert normalize_order_id("1001") is None
    assert normalize_order_id("QB-10001") is None
    assert normalize_order_id("hello") is None
    assert normalize_order_id("") is None


def test_R2a_get_order_returns_full_details() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    order = store.get_order("qb1001")
    assert order is not None
    assert order["order_id"] == "QB-1001"
    assert order["customer_name"] == "Ayesha Siddiqui"
    assert order["area"] == "Gulshan-e-Iqbal"
    assert order["status"] == "delivered"
    assert order["placed_on"] == "2026-12-19"
    assert order["delivered_on"] == "2026-12-20"
    assert order["delivery_fee"] == 150
    assert order["total"] == 3020
    assert len(order["items"]) == 2
    first = order["items"][0]
    assert first == {
        "sku": "F-102",
        "name": "Fresh milk (1 litre)",
        "category": "fresh",
        "qty": 2,
        "price": 260,
        "line_total": 520,
    }


def test_R2b_get_order_unknown_returns_none() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    assert store.get_order("QB-9999") is None
    assert store.get_order("invalid") is None


def test_R3a_order_phone_is_masked() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    order = store.get_order("QB-1001")
    assert order is not None
    assert order["phone"] == "0300-*****67"


def test_R4a_delivery_note_pii_is_masked(tmp_path: Path) -> None:
    orders = json.loads((DATA_DIR / "orders.json").read_text(encoding="utf-8"))
    orders[0]["note"] = (
        "Call 0300-9876543 or email ali@example.com, CNIC 12345-1234567-1, card 4111-2222-3333-4444."
    )
    (tmp_path / "orders.json").write_text(json.dumps(orders), encoding="utf-8")
    (tmp_path / "products.json").write_text(
        (DATA_DIR / "products.json").read_text(encoding="utf-8"), encoding="utf-8"
    )

    store = Store(data_dir=tmp_path, today="2026-12-21")
    order = store.get_order("QB-1001")
    assert order is not None
    assert order["note"] == (
        "Call [PHONE] or email [EMAIL], CNIC [CNIC], card [CARD]."
    )


def test_R5a_mask_pii_labels_and_preserves_other_text() -> None:
    text = (
        "Order QB-1001 Rs 500: phone +92 300 1234567, alt 03001234567, "
        "intl +923001234567, CNIC 42101-1234567-9, email sara.khan@mail.pk, "
        "card 4111 2222 3333 4444 and 4111222233334444."
    )
    masked = mask_pii(text)
    assert masked == (
        "Order QB-1001 Rs 500: phone [PHONE], alt [PHONE], "
        "intl [PHONE], CNIC [CNIC], email [EMAIL], "
        "card [CARD] and [CARD]."
    )


def test_R6a_find_products_by_name_and_sku_limit_5() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    by_name = store.find_products("milk")
    assert len(by_name) >= 1
    assert any(p["sku"] == "F-102" for p in by_name)
    assert {"sku", "name", "category", "price", "in_stock"} <= set(by_name[0].keys())

    by_sku = store.find_products("f-102")
    assert len(by_sku) == 1
    assert by_sku[0]["sku"] == "F-102"

    many = store.find_products("a")
    assert len(many) <= 5


def test_R6b_find_products_empty_query() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    assert store.find_products("") == []
    assert store.find_products("   ") == []


def test_R7a_refund_requires_delivered_order() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    res_placed = store.check_refund("QB-1006", "E-405", "damaged")
    assert res_placed["eligible"] is False
    assert res_placed["amount"] == 0

    res_cancelled = store.check_refund("QB-1007", "G-204", "damaged")
    assert res_cancelled["eligible"] is False
    assert res_cancelled["amount"] == 0


def test_R8a_refund_requires_sku_in_order() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    res = store.check_refund("QB-1001", "E-401", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0

    # Case-insensitive SKU match succeeds
    res_ok = store.check_refund("QB-1001", "f-102", "damaged")
    assert res_ok["eligible"] is True


def test_R9a_refund_reason_normalization_and_invalid() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    assert store.check_refund("QB-1001", "G-201", "Wrong item")["eligible"] is True
    assert store.check_refund("QB-1003", "E-401", "not-working")["eligible"] is True
    res_bad = store.check_refund("QB-1001", "G-201", "broken")
    assert res_bad["eligible"] is False
    assert res_bad["amount"] == 0


def test_R10a_refund_category_reason_matrix() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    # expired: fresh/grocery yes, household/electronics no
    assert store.check_refund("QB-1001", "F-102", "expired")["eligible"] is True
    assert store.check_refund("QB-1003", "E-401", "expired")["eligible"] is False
    # not_working: electronics yes, others no
    assert store.check_refund("QB-1003", "E-401", "not_working")["eligible"] is True
    assert store.check_refund("QB-1001", "G-201", "not_working")["eligible"] is False
    # changed_mind: grocery/household yes, fresh/electronics no
    assert store.check_refund("QB-1001", "G-201", "changed_mind")["eligible"] is True
    assert store.check_refund("QB-1001", "F-102", "changed_mind")["eligible"] is False
    assert store.check_refund("QB-1003", "E-401", "changed_mind")["eligible"] is False


def test_R11a_fresh_refund_day_1_ok_day_2_too_late() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    # QB-1001 delivered 2026-12-20 -> day 1 -> eligible
    assert store.check_refund("QB-1001", "F-102", "damaged")["eligible"] is True
    # QB-1002 delivered 2026-12-19 -> day 2 -> too late for fresh
    res = store.check_refund("QB-1002", "F-104", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R11b_day_8_is_too_late() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    # QB-1003 delivered 2026-12-14 -> day 7 -> eligible
    assert store.check_refund("QB-1003", "E-401", "damaged")["eligible"] is True
    # QB-1004 delivered 2026-12-13 -> day 8 -> too late
    res = store.check_refund("QB-1004", "H-301", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R12a_refund_amount_excludes_delivery_fee() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    # QB-1001: F-102 qty=2, price=260, delivery_fee=150 -> amount=520
    res = store.check_refund("QB-1001", "F-102", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R13a_no_double_refund_for_same_item_line() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    first = store.issue_refund("QB-1001", "F-102", "damaged")
    assert first["ok"] is True

    check_again = store.check_refund("QB-1001", "F-102", "damaged")
    assert check_again["eligible"] is False
    assert check_again["amount"] == 0

    second = store.issue_refund("QB-1001", "F-102", "damaged")
    assert second["ok"] is False


def test_R14a_issue_refund_numbering_and_recheck() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")
    # Refused attempt does not use a number
    bad = store.issue_refund("QB-1004", "H-301", "damaged")
    assert bad["ok"] is False
    assert "error" in bad

    r1 = store.issue_refund("QB-1001", "F-102", "damaged")
    assert r1 == {"ok": True, "refund_id": "RF-0001", "amount": 520}

    r2 = store.issue_refund("QB-1003", "E-401", "not_working")
    assert r2 == {"ok": True, "refund_id": "RF-0002", "amount": 6500}


def test_R15a_create_ticket_validation_and_numbering() -> None:
    store = Store(data_dir=DATA_DIR, today="2026-12-21")

    t1 = store.create_ticket("Customer wants to cancel order", "order_status", "normal", "qb1006")
    assert t1 == {"ok": True, "ticket_id": "T-0001"}

    t2 = store.create_ticket("General question", "other", "low")
    assert t2 == {"ok": True, "ticket_id": "T-0002"}

    # Invalid cases
    assert store.create_ticket("", "other", "low")["ok"] is False
    assert store.create_ticket("x" * 201, "other", "low")["ok"] is False
    assert store.create_ticket("Valid", "bad_cat", "low")["ok"] is False
    assert store.create_ticket("Valid", "other", "super")["ok"] is False
    assert store.create_ticket("Valid", "other", "low", "QB-9999")["ok"] is False


def test_R18a_store_instances_are_isolated() -> None:
    s1 = Store(data_dir=DATA_DIR, today="2026-12-21")
    s2 = Store(data_dir=DATA_DIR, today="2026-12-21")

    assert s1.list_tickets() == []
    assert s1.list_refunds() == []

    s1.issue_refund("QB-1001", "F-102", "damaged")
    s1.create_ticket("Help", "other", "normal")

    assert len(s1.list_refunds()) == 1
    assert len(s1.list_tickets()) == 1
    assert s2.list_refunds() == []
    assert s2.list_tickets() == []
