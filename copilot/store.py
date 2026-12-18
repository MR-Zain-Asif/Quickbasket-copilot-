"""Plain-Python store data, refund rules, and ticket management for QuickBasket."""

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from copilot.config import store_today
from copilot.safety import mask_pii

_ORDER_ID_RE = re.compile(r"^\s*#?\s*qb[-\s]?(\d{4})\s*$", re.IGNORECASE)

_REFUND_MATRIX: dict[str, set[str]] = {
    "damaged": {"fresh", "grocery", "household", "electronics"},
    "wrong_item": {"fresh", "grocery", "household", "electronics"},
    "missing": {"fresh", "grocery", "household", "electronics"},
    "expired": {"fresh", "grocery"},
    "not_working": {"electronics"},
    "changed_mind": {"grocery", "household"},
}

_TICKET_CATEGORIES = {
    "order_status",
    "refund",
    "delivery_problem",
    "product_question",
    "complaint",
    "other",
}

_TICKET_PRIORITIES = {"low", "normal", "high", "urgent"}


def normalize_order_id(text: str) -> str | None:
    """Normalize order ID variations (e.g. 'qb1001', '#QB 1001') to 'QB-1001', or None (R1)."""
    if not isinstance(text, str):
        return None
    match = _ORDER_ID_RE.match(text)
    if not match:
        return None
    return f"QB-{match.group(1)}"


def _mask_order_phone(phone: str) -> str:
    """Mask an order phone number keeping the first 4 and last 2 digits (R3)."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 6:
        return "[PHONE]"
    stars = "*" * (len(digits) - 6)
    return f"{digits[:4]}-{stars}{digits[-2:]}"


def _normalize_reason(reason: str) -> str:
    """Normalize refund reason text to snake_case lowercase (R9)."""
    cleaned = reason.strip().lower().replace("-", "_").replace(" ", "_")
    return re.sub(r"_+", "_", cleaned)


def _resolve_data_dir(data_dir: str | Path) -> Path:
    path = Path(data_dir)
    if path.exists():
        return path
    project_relative = Path(__file__).resolve().parent.parent / path
    if project_relative.exists():
        return project_relative
    return path


class Store:
    """In-memory QuickBasket store backed by JSON data files with isolated refunds and tickets."""

    def __init__(self, data_dir: str | Path = "data", today: str | None = None) -> None:
        resolved_dir = _resolve_data_dir(data_dir)
        orders_raw = json.loads((resolved_dir / "orders.json").read_text(encoding="utf-8"))
        products_raw = json.loads((resolved_dir / "products.json").read_text(encoding="utf-8"))

        self._products: dict[str, dict[str, Any]] = {
            item["sku"].upper(): item for item in products_raw
        }
        self._orders: dict[str, dict[str, Any]] = {
            item["order_id"]: item for item in orders_raw
        }
        today_str = today if today is not None else store_today()
        self._today: date = date.fromisoformat(today_str)
        self._refunds: list[dict[str, Any]] = []
        self._tickets: list[dict[str, Any]] = []

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Return masked order details with enriched item lines, or None if not found (R1–R4)."""
        norm_id = normalize_order_id(order_id)
        if norm_id is None:
            return None
        raw = self._orders.get(norm_id)
        if raw is None:
            return None

        items: list[dict[str, Any]] = []
        for line in raw["items"]:
            sku_upper = line["sku"].upper()
            product = self._products.get(sku_upper, {})
            qty = int(line["qty"])
            price = int(line["price"])
            items.append(
                {
                    "sku": line["sku"],
                    "name": product.get("name", ""),
                    "category": product.get("category", ""),
                    "qty": qty,
                    "price": price,
                    "line_total": qty * price,
                }
            )

        return {
            "order_id": raw["order_id"],
            "customer_name": raw["customer_name"],
            "phone": _mask_order_phone(raw["phone"]),
            "area": raw["area"],
            "note": mask_pii(raw.get("note", "")),
            "status": raw["status"],
            "placed_on": raw["placed_on"],
            "delivered_on": raw["delivered_on"],
            "items": items,
            "delivery_fee": int(raw["delivery_fee"]),
            "total": int(raw["total"]),
        }

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Search products by name or SKU substring (case-insensitive), up to 5 results (R6)."""
        cleaned = query.strip().lower()
        if not cleaned:
            return []

        matches: list[dict[str, Any]] = []
        for product in self._products.values():
            if cleaned in product["name"].lower() or cleaned in product["sku"].lower():
                matches.append(
                    {
                        "sku": product["sku"],
                        "name": product["name"],
                        "category": product["category"],
                        "price": int(product["price"]),
                        "in_stock": bool(product["in_stock"]),
                    }
                )
                if len(matches) >= 5:
                    break
        return matches

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check whether an item line is eligible for a refund and return amount (R7–R13)."""
        norm_id = normalize_order_id(order_id)
        if norm_id is None or norm_id not in self._orders:
            return {"eligible": False, "amount": 0, "message": "Order not found."}

        order = self._orders[norm_id]
        if order["status"] != "delivered":
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Only delivered orders can be refunded (current status: {order['status']}).",
            }

        sku_upper = sku.strip().upper()
        matched_line = next(
            (line for line in order["items"] if line["sku"].upper() == sku_upper),
            None,
        )
        if matched_line is None:
            return {"eligible": False, "amount": 0, "message": f"Item {sku} is not in order {norm_id}."}

        norm_reason = _normalize_reason(reason)
        if norm_reason not in _REFUND_MATRIX:
            return {"eligible": False, "amount": 0, "message": f"Invalid refund reason: {reason}."}

        product = self._products.get(sku_upper, {})
        category = product.get("category", "")
        if category not in _REFUND_MATRIX[norm_reason]:
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Reason '{norm_reason}' is not allowed for category '{category}'.",
            }

        delivered_on_str = order.get("delivered_on")
        if not delivered_on_str:
            return {"eligible": False, "amount": 0, "message": "Order has no delivery date."}

        days_since = (self._today - date.fromisoformat(delivered_on_str)).days
        max_days = 1 if category == "fresh" else 7
        if days_since > max_days or days_since < 0:
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Refund window expired ({days_since} days since delivery; limit is {max_days} days for {category}).",
            }

        already_refunded = any(
            r["order_id"] == norm_id and r["sku"].upper() == sku_upper
            for r in self._refunds
        )
        if already_refunded:
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Item {matched_line['sku']} in order {norm_id} has already been refunded.",
            }

        amount = int(matched_line["qty"]) * int(matched_line["price"])
        return {
            "eligible": True,
            "amount": amount,
            "message": f"Eligible for refund of Rs {amount}.",
        }

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Re-check all refund rules and issue a refund if eligible (R14)."""
        check = self.check_refund(order_id, sku, reason)
        if not check["eligible"]:
            return {"ok": False, "error": check["message"]}

        norm_id = normalize_order_id(order_id)
        assert norm_id is not None
        order = self._orders[norm_id]
        sku_upper = sku.strip().upper()
        matched_line = next(line for line in order["items"] if line["sku"].upper() == sku_upper)

        refund_id = f"RF-{len(self._refunds) + 1:04d}"
        amount = int(check["amount"])
        self._refunds.append(
            {
                "refund_id": refund_id,
                "order_id": norm_id,
                "sku": matched_line["sku"],
                "reason": _normalize_reason(reason),
                "amount": amount,
            }
        )
        return {"ok": True, "refund_id": refund_id, "amount": amount}

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Validate and create a support ticket (R15–R17)."""
        cleaned_summary = summary.strip() if isinstance(summary, str) else ""
        if not (1 <= len(cleaned_summary) <= 200):
            return {"ok": False, "error": "Summary must be between 1 and 200 characters."}

        if category not in _TICKET_CATEGORIES:
            return {"ok": False, "error": f"Invalid category: {category}."}

        if priority not in _TICKET_PRIORITIES:
            return {"ok": False, "error": f"Invalid priority: {priority}."}

        norm_order_id: str | None = None
        if order_id is not None and str(order_id).strip() != "":
            norm_order_id = normalize_order_id(str(order_id))
            if norm_order_id is None or norm_order_id not in self._orders:
                return {"ok": False, "error": f"Order not found: {order_id}."}

        ticket_id = f"T-{len(self._tickets) + 1:04d}"
        self._tickets.append(
            {
                "ticket_id": ticket_id,
                "summary": mask_pii(cleaned_summary),
                "category": category,
                "priority": priority,
                "order_id": norm_order_id,
            }
        )
        return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return all tickets created in this store instance (R18)."""
        return [dict(t) for t in self._tickets]

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return all refunds issued in this store instance (R18)."""
        return [dict(r) for r in self._refunds]
