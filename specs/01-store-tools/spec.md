# Spec: Store tools and privacy

- Feature: 01 Store tools and privacy
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket needs reliable, deterministic store operations (order lookup, product search, refund eligibility & issuance, and support ticket creation) plus personal-data masking so no customer phone, CNIC, email, or card number is exposed.

## 2. User stories
- As a support agent/copilot, I want to look up orders using flexible ID formats and see masked phone numbers and notes, so that customer privacy is protected.
- As a support agent/copilot, I want to search products by name or SKU, so that I can answer stock and price questions.
- As QuickBasket, I want all refund eligibility rules (status, item, reason, category matrix, day limit, amount, no double-refund) enforced in plain logic, so that no invalid refund is ever paid.
- As a support agent/copilot, I want to create support tickets when an issue needs staff follow-up.

## 3. Rules
- **R1:** Order IDs look like `QB-1001` (QB, dash, 4 digits). Variations like `qb1001`, `QB 1001`, `#qb-1001` normalize to `QB-1001`. Anything else is invalid (`None`).
- **R2:** Looking up an order returns `order_id`, `customer_name`, `phone` (masked), `area`, `note` (masked), `status`, `placed_on`, `delivered_on`, `items` (each with `sku`, `name`, `category`, `qty`, `price`, `line_total`), `delivery_fee`, and `total`. Unknown orders return nothing.
- **R3:** Phone numbers on orders are masked to show the first 4 and last 2 digits (e.g., `0300-*****67`).
- **R4:** Delivery notes have all personal data hidden using R5 labels before being returned.
- **R5:** Personal data masking replaces:
  - `[PHONE]`: `03XX-XXXXXXX`, `03XXXXXXXXX`, `+92 3XX XXXXXXX`, `+923XXXXXXXXX` (spaces or dashes allowed between groups)
  - `[CNIC]`: `12345-1234567-1`
  - `[EMAIL]`: email addresses like `name@example.com`
  - `[CARD]`: 16 digits (with optional spaces or dashes in groups of 4)
  - Everything else (order IDs, prices, words) stays unchanged.
- **R6:** Product search matches part of the product name or SKU (case-insensitive), returning at most 5 results with `sku`, `name`, `category`, `price`, `in_stock`. Empty or whitespace-only query returns nothing.
- **R7:** Only `delivered` orders can get a refund.
- **R8:** The item SKU must exist in that order (case-insensitive).
- **R9:** Allowed refund reasons: `damaged`, `wrong_item`, `missing`, `expired`, `not_working`, `changed_mind`. Case-insensitive; spaces or dashes normalize to `_`. Any other reason is refused.
- **R10:** Category-reason matrix:
  - `damaged`, `wrong_item`, `missing`: allowed for `fresh`, `grocery`, `household`, `electronics`
  - `expired`: allowed for `fresh`, `grocery` only
  - `not_working`: allowed for `electronics` only
  - `changed_mind`: allowed for `grocery`, `household` only
- **R11:** Time limit from `delivered_on` (delivery day = day 0): `fresh` = 1 day (day 0 or 1); all other categories = 7 days (day 7 is valid, day 8 is too late).
- **R12:** Refund amount is `qty * price` of that item line. Delivery fee is never refunded.
- **R13:** Each item line (`order_id`, `sku`) can be refunded only once.
- **R14:** Issuing a refund re-runs all refund checks (R7–R13). Refund IDs are `RF-0001`, `RF-0002`, etc. Refused attempts do not consume a number.
- **R15:** A ticket has `summary` (1–200 chars), `category`, `priority`, and optional `order_id`. If `order_id` is provided, the order must exist.
- **R16:** Ticket categories: `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other`. Priorities: `low`, `normal`, `high`, `urgent`.
- **R17:** Ticket IDs are `T-0001`, `T-0002`, etc.
- **R18:** Each store instance maintains its own independent tickets and refunds, starting empty.

## 4. Acceptance criteria
- **R1a:** Given `"#qb-1001"`, `"qb1001"`, `"QB 1001"`, when normalized, then all return `"QB-1001"`.
- **R1b:** Given `"QB-101"` or `"1001"` or `"hello"`, when normalized, then all return `None`.
- **R2a:** Given existing order `"qb1001"`, when looked up, then it returns all required fields including item `name`, `category`, `line_total` and masked `phone`/`note`.
- **R2b:** Given unknown order `"QB-9999"`, when looked up, then it returns `None`.
- **R3a:** Given order phone `"0300-1234567"`, when order is returned, then `phone` is `"0300-*****67"`.
- **R4a:** Given an order whose `note` contains a phone, CNIC, email, or card, when looked up, then `note` has those replaced with `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]`.
- **R5a:** Given text with `+92 300 1234567`, `03001234567`, `12345-1234567-1`, `ali@example.com`, `4111-2222-3333-4444`, and `QB-1001 Rs 500`, when masked, then PII is replaced and `QB-1001 Rs 500` stays intact.
- **R6a:** Given query `"milk"` or `"f-102"`, when searching products, then matching products are returned (at most 5).
- **R6b:** Given empty or whitespace query `""` or `"   "`, when searching products, then `[]` is returned.
- **R7a:** Given a non-delivered order (e.g. `placed` or `cancelled`), when checking refund, then `eligible` is `False` and `amount` is `0`.
- **R8a:** Given a delivered order and an SKU not in the order, when checking refund, then `eligible` is `False`.
- **R9a:** Given reason `"Wrong item"` or `"not-working"`, when checking refund on eligible item, then it is accepted; given `"broken"`, then `eligible` is `False`.
- **R10a:** Given `expired` on `household` or `changed_mind` on `fresh`/`electronics`, when checking refund, then `eligible` is `False`.
- **R11a:** Given `fresh` item on day 1 after delivery, when checking refund, then `eligible` is `True`; on day 2, `eligible` is `False`.
- **R11b:** Given non-fresh item on day 7 after delivery, when checking refund, then `eligible` is `True`; on day 8 (`test_R11b_day_8_is_too_late`), `eligible` is `False`.
- **R12a:** Given item with `qty=2, price=260` and `delivery_fee=150`, when checking refund, then `amount` is `520`.
- **R13a:** Given an item line already refunded, when checking or issuing refund again, then it is refused.
- **R14a:** Given a valid refund, issuing returns `{"ok": True, "refund_id": "RF-0001", "amount": ...}`; a failed attempt returns `{"ok": False, "error": ...}` and does not increment `RF-` numbering.
- **R15a:** Given valid ticket params (and optional valid `order_id`), creating a ticket returns `{"ok": True, "ticket_id": "T-0001"}`; invalid `order_id`, empty/`>200` summary, or invalid category/priority returns `{"ok": False, "error": ...}`.
- **R18a:** Given two separate `Store` instances, creating a ticket or refund in one does not appear in the other.

## 5. Edge cases
- Order ID with surrounding whitespace or lowercase `qb-1001`.
- SKU with lowercase `f-102` when checking/issuing refund.
- Refund reason with extra spaces or hyphens like `"Changed-Mind"`.
- Phone numbers with `+923001234567`, `+92 300 1234567`, `0300-1234567`, `03001234567` not colliding with 16-digit card numbers or 13-digit CNICs.

## 6. Not included
- AI agent, LangChain tools, logging, or CLI (Features 2 and 3).

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| None | All rules specified in `CLIENT-BRIEF.md` and `TECH-REQUIREMENTS.md`. |

## 8. Change log
- v1 (2026-12-17): first version
