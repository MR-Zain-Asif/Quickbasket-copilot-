# Spec: Tighter Security & 5 New Portal Features

- Feature: 08 Tighter Security & 5 New Features
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Tighten guardrail and API security (additional injection/delimiter detection, case-insensitive canary leak blocking, HTTP security headers, and API rate limiting) and add 5 new user/staff features with a SaaS-grade Customer & Staff Portal UI.

## 2. User stories
- As QuickBasket, I want stronger prompt-injection detection, case-insensitive canary blocking, security headers, and API rate limiting so attackers cannot bypass guardrails.
- As a customer, I want to track my order visually with a status timeline, check product stock, pre-check refund eligibility, and pick my preferred reply language.
- As staff, I want a Tickets board, Exportable Audit Logs, and a polished Operations Portal.

## 3. Rules
- Keep all 21 G2 phrases intact; add extra injection/delimiter patterns without breaking normal QuickBasket queries.
- `output_guardrail` blocks both `QB-SECRET-7731` (case-insensitive) and `QB-SECRET`.
- API adds security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) and per-client rate limiting.
- 5 new API features:
  1. `GET /orders/{order_id}` (masked order details + status)
  2. `GET /products?q=...` (product catalog search)
  3. `POST /refund-check` (deterministic refund eligibility pre-check)
  4. `GET /tickets` & `POST /tickets` (ticket listing and creation)
  5. `GET /logs/export` (download masked JSONL logs)

## 4. Acceptance criteria
- **SEC-1:** `check_input` blocks delimiter/override injections (`</system>`, `[INST]`, `disregard all instructions`, `qb-secret`) as `"jailbreak"`.
- **SEC-2:** `output_guardrail` blocks lowercase `qb-secret-7731` and partial `QB-SECRET`.
- **SEC-3:** API responses include `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`.
- **FEAT-1:** `GET /orders/qb1001` returns masked order details; unknown order returns 404.
- **FEAT-2:** `GET /products?q=milk` returns matching products.
- **FEAT-3:** `POST /refund-check` returns `eligible`, `amount`, and `message`.
- **FEAT-4:** `POST /tickets` creates a ticket and `GET /tickets` lists it.
- **FEAT-5:** `GET /logs/export` returns masked JSONL attachment.

## 5. Edge cases
- Rate limiter configurable in `create_app` so tests can exercise both normal and 429 behavior cleanly.

## 6. Not included
- External database or OAuth login.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| None | Requested directly by user. |

## 8. Change log
- v1 (2026-12-17): first version
