# Plan: Supabase Auth, Storefront, Cart & AI Shopping

- Feature: 09 Supabase Auth, Storefront, Cart & AI Shopping

## 1. Architecture
- **`copilot/supabase_db.py`**:
  - `SupabaseDB` class wrapping Supabase Auth (`/auth/v1/*`) and PostgREST (`/rest/v1/*`) via `httpx`.
  - Uses `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` (or `SUPABASE_ANON_KEY`), and `SUPABASE_SECRET_KEY` (or `SUPABASE_SERVICE_ROLE_KEY`).
  - Methods: `signup`, `login`, `get_user`, `ensure_profile`, `seed_products_if_empty`, `list_products`, `get_product`, `get_cart`, `add_to_cart`, `update_cart_qty`, `remove_from_cart`, `clear_cart`, `checkout`, `list_user_orders`, `get_user_order`.
  - Stock limit enforced in `add_to_cart`, `update_cart_qty`, and `checkout`.
  - Delivery fee rule: `0` if `subtotal >= 5000` else `150`.
- **`copilot/agent.py`**:
  - Add `contextvars.ContextVar` for active `user_id` during a chat turn.
  - Optional `db: Any | None = None` parameter on `build_agent(...)` (default `None` so existing callers/tests are 100% compatible).
  - Add shopping tools when `db` is provided: `add_to_cart`, `view_cart`, `remove_from_cart`, `place_order`, `my_orders`.
  - Enhance `get_order` and `check_refund` to also look up Supabase orders for the active user if not in `data/orders.json`.
- **`copilot/api.py`**:
  - Optional `db: Any | None = None` parameter on `create_app(...)`.
  - Auth endpoints: `POST /auth/signup`, `POST /auth/login`, `GET /auth/me`.
  - Store/Cart/Order/Refund endpoints: `GET /store/products`, `GET /cart`, `POST /cart/add`, `PATCH /cart/item`, `DELETE /cart/item/{sku}`, `POST /checkout`, `GET /my-orders`, `GET /my-orders/{order_id}`, `POST /refund-request`.
  - `/chat` reads optional `Authorization: Bearer <token>` header to attach `user_id` to the AI Copilot context.
- **`frontend/index.html`**:
  - Auth Gate view (Login / Sign Up) shown first when unauthenticated; redirects to Storefront on auth.
  - User-focused Storefront with: Store Catalog (search, category filter, stock badge, qty stepper, Add to Cart), Cart & Checkout, My Orders & Order Tracker, Manual Refund Request, AI Copilot Chat (auto-refreshes cart/orders on AI actions), Dark/Light theme, Logout.

## 2. Testing strategy
- `tests/fakes.py`: add `FakeSupabaseDB` for offline deterministic tests.
- `tests/test_supabase_store.py`: test auth endpoints, stock limits, cart CRUD, checkout stock decrement & delivery fee, user orders, manual refund requests, and AI Copilot shopping tools.
- Keep all 60 existing tests passing.
