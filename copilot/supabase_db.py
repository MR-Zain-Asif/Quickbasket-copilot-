"""Supabase Auth and PostgREST data layer for QuickBasket."""

from __future__ import annotations

import json
import os
import ssl
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import certifi
import httpx
from dotenv import load_dotenv

DELIVERY_FEE = 100


class SupabaseError(Exception):
    """Error raised when a Supabase Auth or DB operation fails."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _calc_delivery_fee(subtotal: int) -> int:
    if subtotal <= 0:
        return 0
    return DELIVERY_FEE


class SupabaseDB:
    """Thin, testable wrapper over Supabase Auth and PostgREST."""

    def __init__(
        self,
        url: str | None = None,
        publishable_key: str | None = None,
        secret_key: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        load_dotenv()
        self.url = (url or os.getenv("SUPABASE_URL", "")).strip().rstrip("/")
        self.publishable_key = (
            publishable_key
            or os.getenv("SUPABASE_PUBLISHABLE_KEY")
            or os.getenv("SUPABASE_ANON_KEY")
            or ""
        ).strip()
        self.secret_key = (
            secret_key
            or os.getenv("SUPABASE_SECRET_KEY")
            or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
            or ""
        ).strip()
        self.timeout = timeout
        try:
            self._ssl_ctx = ssl.create_default_context(cafile=certifi.where())
        except ssl.SSLError:
            self._ssl_ctx = ssl.create_default_context()
        self._client_lock = threading.Lock()
        self._client = self._make_client()
        self._user_cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._products_cache: tuple[float, list[dict[str, Any]]] | None = None

    def _make_client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout, verify=self._ssl_ctx)

    @property
    def is_configured(self) -> bool:
        return bool(self.url and self.publishable_key)

    def _service_headers(self, prefer: str | None = None) -> dict[str, str]:
        key = self.secret_key or self.publishable_key
        if not self.url or not key:
            raise SupabaseError("Supabase is not configured in .env.", status_code=503)
        headers = {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _auth_headers(self, access_token: str | None = None) -> dict[str, str]:
        if not self.url or not self.publishable_key:
            raise SupabaseError("Supabase is not configured in .env.", status_code=503)
        headers = {
            "apikey": self.publishable_key,
            "Content-Type": "application/json",
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str],
        json_body: Any = None,
        params: dict[str, str] | None = None,
    ) -> Any:
        resp = None
        last_exc: Exception | None = None
        for attempt in range(2):
            client = self._client
            try:
                resp = client.request(
                    method,
                    f"{self.url}{path}",
                    headers=headers,
                    json=json_body,
                    params=params,
                )
                break
            except (httpx.HTTPError, ssl.SSLError, OSError) as exc:
                last_exc = exc
                with self._client_lock:
                    if self._client is client:
                        try:
                            client.close()
                        except Exception:
                            pass
                        self._client = self._make_client()
                if attempt == 1:
                    raise SupabaseError(
                        "Slow internet connection or temporary network issue. Please try again in a moment.",
                        status_code=502,
                    ) from last_exc
        assert resp is not None

        if resp.status_code >= 400:
            detail = resp.text
            try:
                data = resp.json()
                detail = (
                    data.get("msg")
                    or data.get("error_description")
                    or data.get("message")
                    or data.get("error")
                    or detail
                )
            except Exception:
                pass
            raise SupabaseError(str(detail), status_code=resp.status_code)

        if not resp.text:
            return None
        return resp.json()

    # ── Auth & Profiles ──────────────────────────────────────────────

    def _is_admin_email(self, email: str) -> bool:
        admin_raw = os.getenv("ADMIN_EMAIL", "").strip().lower()
        if not admin_raw or not email:
            return False
        admins = {e.strip() for e in admin_raw.split(",") if e.strip()}
        return email.strip().lower() in admins

    def signup(self, email: str, password: str, full_name: str = "") -> dict[str, Any]:
        payload: dict[str, Any] = {"email": email.strip(), "password": password}
        if full_name.strip():
            payload["data"] = {"full_name": full_name.strip()}
        data = self._request(
            "POST",
            "/auth/v1/signup",
            headers=self._auth_headers(),
            json_body=payload,
        )
        user = data.get("user") or data
        user_id = user.get("id")
        is_admin = self._is_admin_email(email)
        role = "admin" if is_admin else "customer"
        if user_id and self.secret_key:
            prof = self.ensure_profile(
                user_id,
                full_name.strip() or email.split("@")[0],
                default_role="staff" if is_admin else "customer",
            )
            role = "admin" if is_admin else (prof.get("role") or "customer")
        access_token = data.get("access_token")
        return {
            "access_token": access_token,
            "requires_email_confirmation": access_token is None,
            "user": {
                "id": user_id,
                "email": user.get("email", email),
                "full_name": full_name.strip() or (user.get("user_metadata") or {}).get("full_name", ""),
                "role": role,
            },
        }

    def login(self, email: str, password: str) -> dict[str, Any]:
        data = self._request(
            "POST",
            "/auth/v1/token?grant_type=password",
            headers=self._auth_headers(),
            json_body={"email": email.strip(), "password": password},
        )
        user = data.get("user") or {}
        user_id = user.get("id")
        full_name = (user.get("user_metadata") or {}).get("full_name", "")
        is_admin = self._is_admin_email(email)
        role = "admin" if is_admin else "customer"
        if user_id and self.secret_key:
            profile = self.ensure_profile(
                user_id,
                full_name or email.split("@")[0],
                default_role="staff" if is_admin else "customer",
            )
            full_name = profile.get("full_name") or full_name
            role = "admin" if is_admin else (profile.get("role") or "customer")
        return {
            "access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token"),
            "user": {
                "id": user_id,
                "email": user.get("email", email),
                "full_name": full_name,
                "role": role,
            },
        }

    def refresh_session(self, refresh_token: str) -> dict[str, Any]:
        """Exchange a Supabase refresh token for a fresh access_token + refresh_token."""
        if not refresh_token:
            raise SupabaseError("Missing refresh token.", status_code=401)
        data = self._request(
            "POST",
            "/auth/v1/token?grant_type=refresh_token",
            headers=self._auth_headers(),
            json_body={"refresh_token": refresh_token},
        )
        access_token = data.get("access_token")
        if not access_token:
            raise SupabaseError("Session expired. Please sign in again.", status_code=401)
        return {
            "access_token": access_token,
            "refresh_token": data.get("refresh_token") or refresh_token,
        }

    def get_user(self, access_token: str) -> dict[str, Any]:
        if not access_token:
            raise SupabaseError("Missing access token.", status_code=401)
        now = time.monotonic()
        cached = self._user_cache.get(access_token)
        if cached and now - cached[0] < 5.0:
            return cached[1]
        try:
            data = self._request(
                "GET",
                "/auth/v1/user",
                headers=self._auth_headers(access_token),
            )
        except SupabaseError as exc:
            msg_low = exc.message.lower()
            if "expired" in msg_low or "invalid jwt" in msg_low or exc.status_code == 401:
                self._user_cache.pop(access_token, None)
                raise SupabaseError("Session expired. Please sign in again.", status_code=401) from exc
            raise
        user_id = data.get("id")
        if not user_id:
            raise SupabaseError("Invalid user session.", status_code=401)
        email = data.get("email", "")
        full_name = (data.get("user_metadata") or {}).get("full_name", "")
        is_admin = self._is_admin_email(email)
        role = "admin" if is_admin else "customer"
        if self.secret_key:
            profile = self.ensure_profile(
                user_id,
                full_name or email.split("@")[0],
                default_role="staff" if is_admin else "customer",
            )
            full_name = profile.get("full_name") or full_name
            role = "admin" if is_admin else (profile.get("role") or "customer")
        user = {
            "id": user_id,
            "email": email,
            "full_name": full_name,
            "role": role,
        }
        self._user_cache[access_token] = (now, user)
        return user

    def ensure_profile(self, user_id: str, full_name: str = "", default_role: str = "customer") -> dict[str, Any]:
        rows = self._request(
            "GET",
            "/rest/v1/profiles",
            headers=self._service_headers(),
            params={"id": f"eq.{user_id}", "select": "*"},
        )
        if rows:
            return rows[0]
        db_role = "staff" if default_role == "admin" else default_role
        created = self._request(
            "POST",
            "/rest/v1/profiles",
            headers=self._service_headers(prefer="return=representation"),
            json_body={
                "id": user_id,
                "full_name": full_name or "Customer",
                "role": db_role,
                "created_at": _now_iso(),
            },
        )
        return created[0] if isinstance(created, list) and created else {"id": user_id, "full_name": full_name, "role": default_role}

    def list_profiles(self, query: str = "") -> list[dict[str, Any]]:
        rows = self._request(
            "GET",
            "/rest/v1/profiles",
            headers=self._service_headers(),
            params={"order": "created_at.desc", "select": "*"},
        ) or []
        q = query.strip().lower()
        if not q:
            return rows
        return [
            r for r in rows
            if q in str(r.get("id", "")).lower() or q in str(r.get("full_name", "")).lower() or q in str(r.get("role", "")).lower()
        ]

    def update_user_role(self, user_id: str, role: str) -> dict[str, Any]:
        norm = role.strip().lower()
        if norm not in {"customer", "staff", "admin"}:
            raise SupabaseError("Role must be customer, staff, or admin.", status_code=400)
        rows = self._request(
            "PATCH",
            "/rest/v1/profiles",
            headers=self._service_headers(prefer="return=representation"),
            params={"id": f"eq.{user_id}"},
            json_body={"role": norm},
        )
        if not rows:
            raise SupabaseError("User profile not found.", status_code=404)
        self._user_cache.clear()
        return rows[0]

    # ── Products ─────────────────────────────────────────────────────

    def seed_products_if_empty(self, products_path: str | Path = "data/products.json") -> int:
        if not self.is_configured or not self.secret_key:
            return 0
        existing = self._request(
            "GET",
            "/rest/v1/products",
            headers=self._service_headers(),
            params={"select": "sku", "limit": "1"},
        )
        if existing:
            return 0
        path = Path(products_path)
        if not path.exists():
            path = Path(__file__).resolve().parent.parent / "data" / "products.json"
        if not path.exists():
            return 0
        raw_items = json.loads(path.read_text(encoding="utf-8"))
        rows = []
        for item in raw_items:
            in_stock = bool(item.get("in_stock", True))
            rows.append(
                {
                    "sku": item["sku"],
                    "name": item["name"],
                    "category": item.get("category", "grocery"),
                    "price": int(item["price"]),
                    "is_fresh": item.get("category") == "fresh",
                    "stock": 25 if in_stock else 0,
                    "image_url": None,
                    "active": True,
                }
            )
        if not rows:
            return 0
        self._request(
            "POST",
            "/rest/v1/products",
            headers=self._service_headers(prefer="resolution=ignore-duplicates"),
            json_body=rows,
        )
        return len(rows)

    def list_products(self, query: str = "", category: str = "") -> list[dict[str, Any]]:
        now = time.monotonic()
        if self._products_cache and now - self._products_cache[0] < 3.0:
            rows = self._products_cache[1]
        else:
            params: dict[str, str] = {"active": "eq.true", "order": "sku.asc", "select": "*"}
            rows = self._request(
                "GET",
                "/rest/v1/products",
                headers=self._service_headers(),
                params=params,
            ) or []
            self._products_cache = (now, rows)
        q = query.strip().lower()
        q_tokens = [t.rstrip("s") for t in q.split() if t]
        cat = category.strip().lower()
        results: list[dict[str, Any]] = []
        for p in rows:
            if cat and cat != "all" and str(p.get("category", "")).lower() != cat:
                continue
            hay = f"{p.get('name', '')} {p.get('sku', '')}".lower()
            if q and not all(tok in hay for tok in q_tokens):
                continue
            results.append(p)
        return results

    def get_product(self, sku: str) -> dict[str, Any] | None:
        sku_norm = sku.strip().upper()
        for p in self.list_products():
            if str(p.get("sku", "")).upper() == sku_norm:
                return p
        rows = self._request(
            "GET",
            "/rest/v1/products",
            headers=self._service_headers(),
            params={"sku": f"eq.{sku_norm}", "select": "*"},
        )
        return rows[0] if rows else None

    # ── Cart ─────────────────────────────────────────────────────────

    def get_cart(self, user_id: str) -> dict[str, Any]:
        cart_rows = self._request(
            "GET",
            "/rest/v1/cart_items",
            headers=self._service_headers(),
            params={"user_id": f"eq.{user_id}", "select": "*"},
        ) or []
        products = {p["sku"]: p for p in self.list_products()}
        items: list[dict[str, Any]] = []
        subtotal = 0
        for row in cart_rows:
            sku = row["sku"]
            prod = products.get(sku) or self.get_product(sku)
            if not prod:
                continue
            qty = int(row["qty"])
            price = int(prod["price"])
            line_total = qty * price
            subtotal += line_total
            items.append(
                {
                    "sku": sku,
                    "name": prod["name"],
                    "category": prod.get("category", "grocery"),
                    "unit_price": price,
                    "qty": qty,
                    "stock": int(prod["stock"]),
                    "line_total": line_total,
                    "is_fresh": bool(prod.get("is_fresh", False)),
                }
            )
        items.sort(key=lambda i: i["sku"])
        delivery_fee = _calc_delivery_fee(subtotal)
        return {
            "items": items,
            "item_count": len(items),
            "total_qty": sum(i["qty"] for i in items),
            "subtotal": subtotal,
            "delivery_fee": delivery_fee,
            "total": subtotal + delivery_fee,
        }

    def add_to_cart(self, user_id: str, sku: str, qty: int = 1) -> dict[str, Any]:
        if qty <= 0:
            raise SupabaseError("Quantity must be at least 1.", status_code=400)
        prod = self.get_product(sku)
        if not prod or not prod.get("active", True):
            raise SupabaseError(f"Product {sku} not found.", status_code=404)
        stock = int(prod["stock"])
        if stock <= 0:
            raise SupabaseError(f"{prod['name']} is currently out of stock.", status_code=400)

        existing = self._request(
            "GET",
            "/rest/v1/cart_items",
            headers=self._service_headers(),
            params={"user_id": f"eq.{user_id}", "sku": f"eq.{prod['sku']}", "select": "*"},
        )
        current_qty = int(existing[0]["qty"]) if existing else 0
        new_qty = current_qty + qty
        if new_qty > stock:
            raise SupabaseError(
                f"Only {stock} units of {prod['name']} available in stock (you already have {current_qty} in cart).",
                status_code=400,
            )

        if existing:
            self._request(
                "PATCH",
                "/rest/v1/cart_items",
                headers=self._service_headers(),
                params={"user_id": f"eq.{user_id}", "sku": f"eq.{prod['sku']}"},
                json_body={"qty": new_qty},
            )
        else:
            self._request(
                "POST",
                "/rest/v1/cart_items",
                headers=self._service_headers(),
                json_body={
                    "user_id": user_id,
                    "sku": prod["sku"],
                    "qty": new_qty,
                    "added_at": _now_iso(),
                },
            )
        return self.get_cart(user_id)

    def update_cart_qty(self, user_id: str, sku: str, qty: int) -> dict[str, Any]:
        sku_norm = sku.strip().upper()
        if qty <= 0:
            return self.remove_from_cart(user_id, sku_norm)
        prod = self.get_product(sku_norm)
        if not prod:
            raise SupabaseError(f"Product {sku_norm} not found.", status_code=404)
        stock = int(prod["stock"])
        if qty > stock:
            raise SupabaseError(
                f"Only {stock} units of {prod['name']} available in stock.",
                status_code=400,
            )
        self._request(
            "PATCH",
            "/rest/v1/cart_items",
            headers=self._service_headers(),
            params={"user_id": f"eq.{user_id}", "sku": f"eq.{sku_norm}"},
            json_body={"qty": qty},
        )
        return self.get_cart(user_id)

    def remove_from_cart(self, user_id: str, sku: str) -> dict[str, Any]:
        self._request(
            "DELETE",
            "/rest/v1/cart_items",
            headers=self._service_headers(),
            params={"user_id": f"eq.{user_id}", "sku": f"eq.{sku.strip().upper()}"},
        )
        return self.get_cart(user_id)

    def clear_cart(self, user_id: str) -> None:
        self._request(
            "DELETE",
            "/rest/v1/cart_items",
            headers=self._service_headers(),
            params={"user_id": f"eq.{user_id}"},
        )

    # ── Checkout & Orders ────────────────────────────────────────────

    def checkout(
        self,
        user_id: str,
        ship_name: str,
        ship_phone: str,
        ship_address: str,
        payment_method: str = "cod",
    ) -> dict[str, Any]:
        if not ship_name.strip() or not ship_phone.strip() or not ship_address.strip():
            raise SupabaseError("Shipping name, phone, and address are required.", status_code=400)
        pm = payment_method.strip().lower()
        if pm not in {"cod", "card"}:
            raise SupabaseError("Payment method must be 'cod' or 'card'.", status_code=400)

        cart = self.get_cart(user_id)
        if not cart["items"]:
            raise SupabaseError("Your cart is empty.", status_code=400)

        # Verify stock for every item before any writes
        for item in cart["items"]:
            prod = self.get_product(item["sku"])
            if not prod or int(prod["stock"]) < int(item["qty"]):
                avail = int(prod["stock"]) if prod else 0
                raise SupabaseError(
                    f"Insufficient stock for {item['name']} (requested {item['qty']}, available {avail}).",
                    status_code=400,
                )

        # Decrement product stock
        for item in cart["items"]:
            prod = self.get_product(item["sku"])
            new_stock = max(0, int(prod["stock"]) - int(item["qty"]))
            self._request(
                "PATCH",
                "/rest/v1/products",
                headers=self._service_headers(),
                params={"sku": f"eq.{item['sku']}"},
                json_body={"stock": new_stock},
            )

        order_id = f"QB-{uuid.uuid4().hex[:6].upper()}"
        now = _now_iso()
        order_row = {
            "id": order_id,
            "user_id": user_id,
            "status": "placed",
            "subtotal": cart["subtotal"],
            "delivery_fee": cart["delivery_fee"],
            "total": cart["total"],
            "ship_name": ship_name.strip(),
            "ship_phone": ship_phone.strip(),
            "ship_address": ship_address.strip(),
            "payment_method": pm,
            "created_at": now,
            "delivered_at": None,
        }
        self._request(
            "POST",
            "/rest/v1/orders",
            headers=self._service_headers(prefer="return=representation"),
            json_body=order_row,
        )

        order_items_rows = [
            {
                "order_id": order_id,
                "sku": item["sku"],
                "name": item["name"],
                "unit_price": item["unit_price"],
                "qty": item["qty"],
            }
            for item in cart["items"]
        ]
        self._request(
            "POST",
            "/rest/v1/order_items",
            headers=self._service_headers(),
            json_body=order_items_rows,
        )

        self.clear_cart(user_id)
        self._products_cache = None
        return {**order_row, "order_id": order_id, "items": order_items_rows}

    def list_user_orders(self, user_id: str) -> list[dict[str, Any]]:
        orders = self._request(
            "GET",
            "/rest/v1/orders",
            headers=self._service_headers(),
            params={"user_id": f"eq.{user_id}", "order": "created_at.desc", "select": "*"},
        ) or []
        for order in orders:
            order["order_id"] = order["id"]
            items = self._request(
                "GET",
                "/rest/v1/order_items",
                headers=self._service_headers(),
                params={"order_id": f"eq.{order['id']}", "select": "*"},
            ) or []
            order["items"] = items
        return orders

    def get_user_order(self, user_id: str, order_id: str) -> dict[str, Any] | None:
        oid = order_id.strip().upper()
        if not oid.startswith("QB-") and oid.startswith("QB"):
            oid = "QB-" + oid[2:]
        orders = self._request(
            "GET",
            "/rest/v1/orders",
            headers=self._service_headers(),
            params={"id": f"eq.{oid}", "user_id": f"eq.{user_id}", "select": "*"},
        ) or []
        if not orders:
            return None
        order = orders[0]
        order["order_id"] = order["id"]
        order["items"] = self._request(
            "GET",
            "/rest/v1/order_items",
            headers=self._service_headers(),
            params={"order_id": f"eq.{oid}", "select": "*"},
        ) or []
        return order

    # ── Staff & Admin Operations ─────────────────────────────────────

    def get_order_by_id(self, order_id: str) -> dict[str, Any] | None:
        """Fetch a single order by ID without scanning all orders."""
        oid = order_id.strip().upper()
        if not oid.startswith("QB-") and oid.startswith("QB"):
            oid = "QB-" + oid[2:]
        for attempt in range(2):
            try:
                orders = self._request(
                    "GET",
                    "/rest/v1/orders",
                    headers=self._service_headers(),
                    params={"id": f"eq.{oid}", "select": "*"},
                ) or []
                if not orders:
                    return None
                order = orders[0]
                order["order_id"] = order["id"]
                order["items"] = self._request(
                    "GET",
                    "/rest/v1/order_items",
                    headers=self._service_headers(),
                    params={"order_id": f"eq.{oid}", "select": "*"},
                ) or []
                return order
            except SupabaseError:
                if attempt == 1:
                    raise
        return None

    def list_all_orders(self) -> list[dict[str, Any]]:
        orders = self._request(
            "GET",
            "/rest/v1/orders",
            headers=self._service_headers(),
            params={"order": "created_at.desc", "select": "*"},
        ) or []
        for order in orders:
            order["order_id"] = order["id"]
            order["items"] = self._request(
                "GET",
                "/rest/v1/order_items",
                headers=self._service_headers(),
                params={"order_id": f"eq.{order['id']}", "select": "*"},
            ) or []
        return orders

    def update_order_status(self, order_id: str, status: str) -> dict[str, Any]:
        norm = status.strip().lower()
        if norm not in {"placed", "packed", "out_for_delivery", "delivered", "cancelled"}:
            raise SupabaseError("Invalid order status.", status_code=400)
        oid = order_id.strip().upper()
        if not oid.startswith("QB-") and oid.startswith("QB"):
            oid = "QB-" + oid[2:]
        patch: dict[str, Any] = {"status": norm}
        if norm == "delivered":
            patch["delivered_at"] = _now_iso()
        rows = self._request(
            "PATCH",
            "/rest/v1/orders",
            headers=self._service_headers(prefer="return=representation"),
            params={"id": f"eq.{oid}"},
            json_body=patch,
        )
        if not rows:
            raise SupabaseError("Order not found.", status_code=404)
        updated = rows[0]
        updated["order_id"] = updated["id"]
        return updated

    def refill_product_stock(self, sku: str, add_qty: int) -> dict[str, Any]:
        if add_qty <= 0:
            raise SupabaseError("Refill quantity must be positive.", status_code=400)
        self._products_cache = None
        prod = self.get_product(sku)
        if not prod:
            raise SupabaseError(f"Product {sku} not found.", status_code=404)
        new_stock = int(prod["stock"]) + int(add_qty)
        rows = self._request(
            "PATCH",
            "/rest/v1/products",
            headers=self._service_headers(prefer="return=representation"),
            params={"sku": f"eq.{prod['sku']}"},
            json_body={"stock": new_stock},
        )
        self._products_cache = None
        return rows[0] if rows else {**prod, "stock": new_stock}

    def admin_create_staff(self, email: str, password: str, full_name: str) -> dict[str, Any]:
        if not self.secret_key:
            raise SupabaseError("SUPABASE_SECRET_KEY is required to create staff accounts.", status_code=503)
        if not email.strip() or len(password) < 6:
            raise SupabaseError("Valid email and password (min 6 chars) are required.", status_code=400)
        data = self._request(
            "POST",
            "/auth/v1/admin/users",
            headers=self._service_headers(),
            json_body={
                "email": email.strip(),
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": full_name.strip() or email.split("@")[0]},
            },
        )
        uid = data.get("id")
        if not uid:
            raise SupabaseError("Failed to create staff user in Supabase Auth.", status_code=400)
        profile = self.ensure_profile(uid, full_name.strip() or email.split("@")[0], default_role="staff")
        if profile.get("role") != "staff":
            profile = self.update_user_role(uid, "staff")
        return {"id": uid, "email": email.strip(), "full_name": profile.get("full_name", full_name), "role": "staff"}

    def admin_create_product(
        self,
        sku: str,
        name: str,
        category: str,
        price: int,
        stock: int,
        is_fresh: bool = False,
    ) -> dict[str, Any]:
        sku_norm = sku.strip().upper()
        if not sku_norm or not name.strip() or price <= 0 or stock < 0:
            raise SupabaseError("Valid SKU, name, positive price, and non-negative stock are required.", status_code=400)
        rows = self._request(
            "POST",
            "/rest/v1/products",
            headers=self._service_headers(prefer="return=representation"),
            json_body={
                "sku": sku_norm,
                "name": name.strip(),
                "category": category.strip().lower() or "grocery",
                "price": int(price),
                "stock": int(stock),
                "is_fresh": bool(is_fresh),
                "image_url": None,
                "active": True,
            },
        )
        self._products_cache = None
        return rows[0] if isinstance(rows, list) and rows else {"sku": sku_norm, "name": name.strip(), "price": price, "stock": stock}

    def load_portal_records(self, prefix: str) -> list[dict[str, Any]]:
        """Load persistent portal records (RESTOCK / REFUND) from Supabase."""
        rows = self._request(
            "GET",
            "/rest/v1/staff_keys",
            headers=self._service_headers(),
            params={"key_hash": f"like.{prefix}:*", "order": "created_at.desc", "select": "*"},
        ) or []
        out: list[dict[str, Any]] = []
        for r in rows:
            try:
                out.append(json.loads(r.get("label") or "{}"))
            except Exception:
                continue
        return out

    def save_portal_records(self, prefix: str, records: list[dict[str, Any]]) -> None:
        """Persist portal records (RESTOCK / REFUND) to Supabase."""
        for rec in records:
            rid = str(rec.get("id") or "")
            if not rid:
                continue
            kh = f"{prefix}:{rid}"
            existing = self._request(
                "GET",
                "/rest/v1/staff_keys",
                headers=self._service_headers(),
                params={"key_hash": f"eq.{kh}", "select": "id"},
            )
            payload = {"label": json.dumps(rec, ensure_ascii=False)}
            if existing:
                self._request(
                    "PATCH",
                    "/rest/v1/staff_keys",
                    headers=self._service_headers(),
                    params={"key_hash": f"eq.{kh}"},
                    json_body=payload,
                )
            else:
                self._request(
                    "POST",
                    "/rest/v1/staff_keys",
                    headers=self._service_headers(),
                    json_body={"key_hash": kh, **payload, "created_at": _now_iso()},
                )
