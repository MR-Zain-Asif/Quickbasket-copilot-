# Plan: Staff & Admin (CEO) Portal

- Feature: 10 Staff & Admin (CEO) Portal

## 1. Architecture
- **`copilot/supabase_db.py`**:
  - Support `ADMIN_EMAIL` env var in `ensure_profile` / `get_user` / `login` so CEO bootstraps cleanly.
  - Add `list_profiles(query="")`, `update_user_role(user_id, role)`, `list_all_orders()`, `update_order_status(order_id, status)`, `update_product_stock(sku, delta_or_qty)`.
- **`copilot/api.py`**:
  - Role guards `_require_staff(request)` (`staff` or `admin`) and `_require_admin(request)` (`admin`).
  - Admin routes: `GET /admin/users`, `POST /admin/users/{user_id}/role`, `POST /restock-requests/{req_id}/order`.
  - Staff routes: `GET /staff/orders`, `PATCH /staff/orders/{order_id}/status`, `GET /restock-requests`, `POST /restock-requests`, `POST /restock-requests/{req_id}/refill`.
  - Persist restock requests in a JSON file (`logs/restock_requests.json` or temp path in tests).
- **`frontend/index.html`**:
  - Route after login by `user.role`: `customer` -> Store, `staff` -> Staff Portal, `admin` -> Admin (CEO) Portal.
  - Staff Portal: Inventory & Out-of-Stock checkboxes -> Transfer to CEO, Incoming Stock Refill button, Customer Orders status buttons (`Pack`, `Out for Delivery`, `Mark Delivered`), Pending Refund Approvals.
  - Admin (CEO) Portal: User Search & Role Assignment (`Make Staff` / `Customer`), Staff Restock Requests -> Order Stock button, plus quick switcher to view Staff Portal.
- **`tests/test_staff_admin.py`**:
  - Offline tests with `FakeSupabaseDB` covering `ROLE-1`, `ROLE-2`, `STOCK-1`, `ORD-1`.
