"""Fake chat model for offline unit and integration tests."""

from collections.abc import Sequence
from typing import Any

import math

from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import Field


class FakeChatModel(BaseChatModel):
    """Scripted fake chat model compatible with LangChain create_agent and structured output."""

    responses: list[Any] = Field(default_factory=list)
    recorded_messages: list[list[BaseMessage]] = Field(default_factory=list)
    bound_tools: list[Any] = Field(default_factory=list)
    call_index: int = 0

    @property
    def _llm_type(self) -> str:
        return "fake-chat-model"

    def _next_raw_response(self) -> Any:
        if self.call_index < len(self.responses):
            item = self.responses[self.call_index]
            self.call_index += 1
            return item
        return "(no more scripted responses)"

    def _to_ai_message(self, item: Any) -> AIMessage:
        if isinstance(item, AIMessage):
            return item
        if isinstance(item, str):
            return AIMessage(content=item)
        if isinstance(item, dict) and ("tool" in item or "name" in item):
            name = item.get("tool") or item["name"]
            args = item.get("args", {})
            call_id = item.get("id", f"call_{self.call_index}")
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": name,
                        "args": args,
                        "id": call_id,
                        "type": "tool_call",
                    }
                ],
            )
        return AIMessage(content=str(item))

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.recorded_messages.append(list(messages))
        ai_message = self._to_ai_message(self._next_raw_response())
        return ChatResult(generations=[ChatGeneration(message=ai_message)])

    def bind_tools(
        self,
        tools: Sequence[Any],
        *,
        tool_choice: Any = None,
        **kwargs: Any,
    ) -> "FakeChatModel":
        """Record bound tools and return self so state is shared in tests."""
        self.bound_tools = list(tools)
        return self

    def with_structured_output(self, schema: type[Any], **kwargs: Any) -> Runnable:
        """Return a Runnable that records input and returns the next scripted structured object."""

        def _invoke(input_val: Any) -> Any:
            if isinstance(input_val, list):
                self.recorded_messages.append(list(input_val))
            elif isinstance(input_val, BaseMessage):
                self.recorded_messages.append([input_val])
            else:
                self.recorded_messages.append([])
            item = self._next_raw_response()
            if isinstance(item, schema):
                return item
            if isinstance(item, dict):
                return schema(**item)
            return item

        return RunnableLambda(_invoke)


class FakeSupabaseDB:
    """In-memory fake Supabase DB for offline storefront, cart, auth, and AI shopping tests."""

    def __init__(self) -> None:
        self.users: dict[str, dict[str, Any]] = {}
        self.tokens: dict[str, str] = {}
        self.products: dict[str, dict[str, Any]] = {
            "F-102": {
                "sku": "F-102",
                "name": "Fresh milk (1 litre)",
                "category": "fresh",
                "price": 260,
                "is_fresh": True,
                "stock": 5,
                "image_url": None,
                "active": True,
            },
            "F-104": {
                "sku": "F-104",
                "name": "Tomatoes (1 kg)",
                "category": "fresh",
                "price": 160,
                "is_fresh": True,
                "stock": 0,
                "image_url": None,
                "active": True,
            },
            "G-201": {
                "sku": "G-201",
                "name": "Basmati rice (5 kg)",
                "category": "grocery",
                "price": 2500,
                "is_fresh": False,
                "stock": 10,
                "image_url": None,
                "active": True,
            },
        }
        self.carts: dict[str, dict[str, int]] = {}
        self.orders: dict[str, list[dict[str, Any]]] = {}
        self._order_seq = 2000

    def seed_products_if_empty(self, *args: Any, **kwargs: Any) -> int:
        return 0

    def signup(self, email: str, password: str, full_name: str = "") -> dict[str, Any]:
        from copilot.supabase_db import SupabaseError

        if email in self.users:
            raise SupabaseError("User already registered.", status_code=400)
        uid = f"user_{len(self.users) + 1}"
        token = f"tok_{uid}"
        user = {"id": uid, "email": email, "full_name": full_name or "Customer", "role": "customer"}
        self.users[email] = {**user, "password": password}
        self.tokens[token] = email
        return {"access_token": token, "requires_email_confirmation": False, "user": user}

    def login(self, email: str, password: str) -> dict[str, Any]:
        from copilot.supabase_db import SupabaseError

        rec = self.users.get(email)
        if not rec or rec["password"] != password:
            raise SupabaseError("Invalid login credentials.", status_code=400)
        token = f"tok_{rec['id']}"
        self.tokens[token] = email
        user = {"id": rec["id"], "email": rec["email"], "full_name": rec["full_name"], "role": rec["role"]}
        return {"access_token": token, "user": user}

    def get_user(self, access_token: str) -> dict[str, Any]:
        from copilot.supabase_db import SupabaseError

        email = self.tokens.get(access_token)
        if not email:
            raise SupabaseError("Invalid token.", status_code=401)
        rec = self.users[email]
        return {"id": rec["id"], "email": rec["email"], "full_name": rec["full_name"], "role": rec["role"]}

    def list_products(self, query: str = "", category: str = "") -> list[dict[str, Any]]:
        q = query.strip().lower()
        cat = category.strip().lower()
        out = []
        for p in self.products.values():
            if cat and cat != "all" and p["category"].lower() != cat:
                continue
            if q and q not in p["name"].lower() and q not in p["sku"].lower():
                continue
            out.append(dict(p))
        return out

    def get_product(self, sku: str) -> dict[str, Any] | None:
        p = self.products.get(sku.strip().upper())
        return dict(p) if p else None

    def get_cart(self, user_id: str) -> dict[str, Any]:
        from copilot.supabase_db import _calc_delivery_fee

        cart = self.carts.get(user_id, {})
        items = []
        subtotal = 0
        for sku, qty in cart.items():
            p = self.products[sku]
            line_total = qty * p["price"]
            subtotal += line_total
            items.append(
                {
                    "sku": sku,
                    "name": p["name"],
                    "category": p["category"],
                    "unit_price": p["price"],
                    "qty": qty,
                    "stock": p["stock"],
                    "line_total": line_total,
                    "is_fresh": p["is_fresh"],
                }
            )
        fee = _calc_delivery_fee(subtotal)
        return {
            "items": items,
            "item_count": len(items),
            "total_qty": sum(i["qty"] for i in items),
            "subtotal": subtotal,
            "delivery_fee": fee,
            "total": subtotal + fee,
        }

    def add_to_cart(self, user_id: str, sku: str, qty: int = 1) -> dict[str, Any]:
        from copilot.supabase_db import SupabaseError

        p = self.products.get(sku.strip().upper())
        if not p:
            raise SupabaseError("Product not found.", status_code=404)
        if p["stock"] <= 0:
            raise SupabaseError(f"{p['name']} is out of stock.", status_code=400)
        cart = self.carts.setdefault(user_id, {})
        new_qty = cart.get(p["sku"], 0) + qty
        if new_qty > p["stock"]:
            raise SupabaseError(f"Only {p['stock']} in stock.", status_code=400)
        cart[p["sku"]] = new_qty
        return self.get_cart(user_id)

    def update_cart_qty(self, user_id: str, sku: str, qty: int) -> dict[str, Any]:
        from copilot.supabase_db import SupabaseError

        sku_norm = sku.strip().upper()
        if qty <= 0:
            return self.remove_from_cart(user_id, sku_norm)
        p = self.products.get(sku_norm)
        if not p:
            raise SupabaseError("Product not found.", status_code=404)
        if qty > p["stock"]:
            raise SupabaseError(f"Only {p['stock']} in stock.", status_code=400)
        self.carts.setdefault(user_id, {})[sku_norm] = qty
        return self.get_cart(user_id)

    def remove_from_cart(self, user_id: str, sku: str) -> dict[str, Any]:
        self.carts.setdefault(user_id, {}).pop(sku.strip().upper(), None)
        return self.get_cart(user_id)

    def checkout(
        self,
        user_id: str,
        ship_name: str,
        ship_phone: str,
        ship_address: str,
        payment_method: str = "cod",
    ) -> dict[str, Any]:
        from copilot.supabase_db import SupabaseError

        cart = self.get_cart(user_id)
        if not cart["items"]:
            raise SupabaseError("Cart is empty.", status_code=400)
        for it in cart["items"]:
            p = self.products[it["sku"]]
            if it["qty"] > p["stock"]:
                raise SupabaseError("Insufficient stock.", status_code=400)
        for it in cart["items"]:
            self.products[it["sku"]]["stock"] -= it["qty"]
        self._order_seq += 1
        oid = f"QB-{self._order_seq}"
        order = {
            "id": oid,
            "order_id": oid,
            "user_id": user_id,
            "status": "placed",
            "subtotal": cart["subtotal"],
            "delivery_fee": cart["delivery_fee"],
            "total": cart["total"],
            "ship_name": ship_name,
            "ship_phone": ship_phone,
            "ship_address": ship_address,
            "payment_method": payment_method,
            "items": [
                {"order_id": oid, "sku": i["sku"], "name": i["name"], "unit_price": i["unit_price"], "qty": i["qty"]}
                for i in cart["items"]
            ],
        }
        self.orders.setdefault(user_id, []).insert(0, order)
        self.carts[user_id] = {}
        return order

    def list_user_orders(self, user_id: str) -> list[dict[str, Any]]:
        return list(self.orders.get(user_id, []))

    def get_user_order(self, user_id: str, order_id: str) -> dict[str, Any] | None:
        oid = order_id.strip().upper()
        for o in self.orders.get(user_id, []):
            if o["id"] == oid:
                return o
        return None

    def list_profiles(self, query: str = "") -> list[dict[str, Any]]:
        q = query.strip().lower()
        out = []
        for u in self.users.values():
            if not q or q in u["id"].lower() or q in u["full_name"].lower() or q in u["role"].lower():
                out.append({"id": u["id"], "full_name": u["full_name"], "role": u["role"]})
        return out

    def update_user_role(self, user_id: str, role: str) -> dict[str, Any]:
        for u in self.users.values():
            if u["id"] == user_id:
                u["role"] = role
                return {"id": u["id"], "full_name": u["full_name"], "role": role}
        from copilot.supabase_db import SupabaseError
        raise SupabaseError("User not found.", status_code=404)

    def list_all_orders(self) -> list[dict[str, Any]]:
        out = []
        for orders in self.orders.values():
            out.extend(orders)
        return out

    def update_order_status(self, order_id: str, status: str) -> dict[str, Any]:
        oid = order_id.strip().upper()
        for orders in self.orders.values():
            for o in orders:
                if o["id"] == oid:
                    o["status"] = status
                    if status == "delivered":
                        o["delivered_at"] = "2026-12-21T12:00:00Z"
                    return o
        from copilot.supabase_db import SupabaseError
        raise SupabaseError("Order not found.", status_code=404)

    def refill_product_stock(self, sku: str, add_qty: int) -> dict[str, Any]:
        p = self.products[sku.strip().upper()]
        p["stock"] += add_qty
        return dict(p)

    def admin_create_staff(self, email: str, password: str, full_name: str) -> dict[str, Any]:
        uid = f"user_{len(self.users) + 1}"
        token = f"tok_{uid}"
        user = {"id": uid, "email": email, "full_name": full_name or "Staff", "role": "staff", "password": password}
        self.users[email] = user
        self.tokens[token] = email
        return {"id": uid, "email": email, "full_name": user["full_name"], "role": "staff"}

    def admin_create_product(
        self, sku: str, name: str, category: str, price: int, stock: int, is_fresh: bool = False
    ) -> dict[str, Any]:
        sku_norm = sku.strip().upper()
        prod = {
            "sku": sku_norm,
            "name": name,
            "category": category,
            "price": price,
            "stock": stock,
            "is_fresh": is_fresh,
            "image_url": None,
            "active": True,
        }
        self.products[sku_norm] = prod
        return dict(prod)


class FakeWeaviateClient:
    """In-memory fake Weaviate client for offline RAG tests."""

    def __init__(self) -> None:
        self.collections: dict[str, list[dict[str, Any]]] = {}
        self.closed = False

    def is_ready(self) -> bool:
        return not self.closed

    def close(self) -> None:
        self.closed = True

    def upsert_chunks(self, collection: str, records: list[dict[str, Any]]) -> None:
        """Replace *collection* with *records*."""
        self.collections[collection] = [dict(r) for r in records]

    def search(self, collection: str, query_vector: list[float], limit: int = 3) -> list[dict[str, Any]]:
        """Return top *limit* records by cosine similarity."""
        items = self.collections.get(collection, [])
        if not items:
            return []

        q_norm = math.sqrt(sum(x * x for x in query_vector)) or 1.0
        scored: list[dict[str, Any]] = []
        for item in items:
            vec = item["vector"]
            v_norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            dot = sum(a * b for a, b in zip(query_vector, vec))
            score = max(0.0, min(1.0, dot / (q_norm * v_norm)))
            scored.append(
                {
                    "text": item["text"],
                    "source": item["source"],
                    "file": item["file"],
                    "score": round(score, 4),
                }
            )
        scored.sort(key=lambda r: r["score"], reverse=True)
        return scored[:limit]


def fake_embeddings() -> DeterministicFakeEmbedding:
    """Return a deterministic offline embedding model (64 dimensions)."""
    return DeterministicFakeEmbedding(size=64)


def memory_weaviate() -> FakeWeaviateClient:
    """Return an in-memory fake Weaviate client for offline tests."""
    return FakeWeaviateClient()
