# Spec: Staff & Admin (CEO) Portal

- Feature: 10 Staff & Admin (CEO) Portal
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Add role-based Staff and Admin (CEO) portals using the existing customer Login/Sign Up flow. Admin can search users and assign the `staff` role, approve/order restock lists sent by Staff, and Staff can manage inventory restock requests, refill arrived stock, and advance customer orders through `placed -> packed -> out_for_delivery -> delivered`.

## 2. User stories
- As an Admin (CEO), I want to search signed-up users and assign them the `staff` role so they automatically land in the Staff Portal on login.
- As Staff, I want to view in-stock and out-of-stock products, tick out-of-stock items, and transfer the restock list to the Admin (CEO).
- As an Admin (CEO), I want to view restock lists from Staff and place/approve the restock order so Staff receives the incoming stock.
- As Staff, I want to refill arrived stock into the store inventory and update customer order statuses (`packed`, `out_for_delivery`, `delivered`).

## 3. Rules
- All users use the same Login / Sign Up flow; routing happens automatically based on `profiles.role` (`customer`, `staff`, `admin`).
- Only `admin` users can change user roles or approve/order restock requests.
- Only `staff` or `admin` users can view all customer orders, update order statuses, submit restock lists, or refill stock.
- Advancing an order to `delivered` records `delivered_at`.

## 4. Acceptance criteria
- **ROLE-1:** Admin can create staff accounts directly (`POST /admin/staff/create`), search/promote users (`staff`), and access `/admin`; Staff access `/staff`; Customers access `/customer`.
- **ROLE-2:** Customer tokens receive 403 on `/staff/*` and `/admin/*` endpoints (including `/staff/chat`).
- **STOCK-1:** Staff can submit ticked out-of-stock items as a restock request (or via Staff AI Copilot); Admin can order/approve it or add new products; Staff can refill stock and view restock history.
- **ORD-1:** Staff can advance customer orders (`placed` -> `packed` -> `out_for_delivery` -> `delivered`) manually or via Staff AI Copilot (`copilot/staff_agent.py`) with full guardrails.
- **REF-1:** CEO can review and approve/reject customer refund requests; customers receive an in-app Refund Approved pop-up notification.

## 5. Edge cases
- Invalid order status values return 400.
- `ADMIN_EMAIL` environment variable (if set) automatically grants `admin` role on login/me for initial CEO bootstrap.

## 6. Change log
- v1 (2026-12-19): first version
