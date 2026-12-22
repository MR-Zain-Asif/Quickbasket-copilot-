# Spec: Tickets, Handover and Staff Desk

- Feature: 06 Tickets, Handover & Staff Desk
- Status: Done

## 1. Goal
Provide SQLite-persisted ticket management (`TicketDesk`), automatic handover detection (`detect_handover`), ticket triage (`X4`), and terminal `staff` commands in `copilot/cli.py` for QuickBasket staff to list, inspect, reply, update status, and approve/reject refund tickets. (Phase 1's `frontend/` staff/admin portal remains untouched.)

## 2. User stories
- As a customer, when I report a safety/legal issue, ask for a human, or request a refund > Rs 1,000, I get a tracked ticket with its number and status.
- As QuickBasket staff, I can view open tickets (urgent first), inspect details, reply, change status, and approve or reject refund tickets from the terminal.

## 3. Rules
- T1, T2: Tickets stored in SQLite (`DB_PATH`); fields include `ticket_id`, `customer_id`, `order_id`, `category`, `priority`, `status`, `reason`, `summary` (1-200 chars), `chat_summary` (masked, <= 500 chars), timestamps, `staff_reply`, `internal_note`, `sku`, `amount`.
- T3: Allowed status transitions via `MOVES`; `closed` is final.
- T4, T5: `detect_handover` detects `safety` (R21), `legal` (R22), `asked_for_human` (T5) in that order.
- T6, X4: Every new ticket can be triaged (`triage_message`), keeping the higher priority of `REASONS[reason]` and triage; triage failure never loses a ticket.
- T7: At most one open ticket per `(customer_id, order_id)` or `(customer_id, reason)` without an order; duplicates append to `internal_note` and return `existing: True`.
- T10: `for_customer` returns only `ticket_id`, `status`, `summary`, `order_id`, `staff_reply` (never `internal_note`).
- T11: Staff terminal commands (`staff tickets`, `staff ticket <id>`, `staff reply <id> <text>`, `staff status <id> <status>`, `staff approve <id>`, `staff reject <id> <reason>`). Approving re-checks all store refund rules (R14).
- T12: Log `ticket_updated`, `refund_paid`, `ticket_created`, `escalated`.

## 4. Acceptance criteria
- T1-a: Tickets survive creating a new `TicketDesk(db_path)` on the same file.
- T3-a: Invalid status moves return `{"ok": False, "error": ...}`.
- T4-a: `detect_handover` prioritizes `safety` > `legal` > `asked_for_human`.
- T6-a: Triage failure falls back to reason defaults without losing the ticket.
- T7-a: Duplicate open tickets return `existing: True` and append to `internal_note`.
- T10-a: `for_customer` omits `internal_note` and other customers' tickets.
- T11-a: `approve_refund_ticket` re-checks store rules and prevents double-refunds; `staff` CLI commands work end-to-end.

## 5. Edge cases
- Approving a ticket without `order_id`/`sku` returns `{"ok": False, "error": ...}`.
- Rejecting or replying to a non-existent ticket returns `{"ok": False, "error": ...}`.

## 6. Not included
- Staff web page (bonus after Feature 8; Phase 1 `frontend/` stays as-is).

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Keep Phase 1 `frontend/` staff/admin portal? | Yes, Phase 1 `frontend/` stays untouched; Feature 6 adds terminal `staff` commands. |

## 8. Change log
- v1 (2026-12-21): initial spec for Feature 6.
