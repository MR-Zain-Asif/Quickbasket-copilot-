# Spec: Professional UI, Separate Staff Refund Approval & Triage Portal

- Feature: 07 Professional UI & Staff Portal
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Upgrade the QuickBasket web interface to a professional, modern Customer + Staff Portal where customers never see staff refund approval buttons (instead seeing a polite confirmation that our team will review and process their refund), while staff have a dedicated portal to review/approve refunds, triage messages, and inspect audit logs without raw JSON strings.

## 2. User stories
- As a customer, when my refund requires approval, I want to see a polite message ("Our team will review and process your refund shortly") instead of staff approval controls.
- As staff, I want a dedicated Staff Portal tab with a Pending Refunds queue (clean formatted details, Approve/Reject with reason), a Message Triage tool, and a live Audit Log table.

## 3. Rules
- Keep all existing guardrails (`G1`–`G10`), PII masking, and JSONL logging active on every endpoint.
- Customer chat view never shows Approve/Reject controls; it displays a polite team-review message when `pending_approval` is returned.
- Staff Portal lists pending approvals via `GET /pending` with structured fields (no raw JSON dumps) and approves/rejects via `POST /approve`.
- Staff Portal includes a Message Triage form backed by `POST /triage` (reusing `triage_message` and `apply_priority_rules`).
- No API keys ever go to the browser; all dynamic text in the UI is rendered safely (XSS-safe).

## 4. Acceptance criteria
- **UI-1:** `GET /pending` returns the list of pending refund approvals with `thread_id`, `tool`, `order_id`, `sku`, `reason`.
- **UI-2:** `POST /chat` returning `pending_approval` includes a polite customer-facing `reply` ("Your refund request has been forwarded to our team. Our staff will review and process it shortly.") while keeping `pending_approval` populated for the Staff Portal.
- **UI-3:** `POST /triage` classifies a message using `triage_message` and returns the structured `TicketTriage` fields.
- **UI-4:** `frontend/index.html` separates Customer Chat and Staff Portal views and renders without exposing any API keys.

## 5. Edge cases
- Approving or rejecting a refund removes it from `GET /pending` and updates the thread reply.
- Empty triage message returns HTTP 400.

## 6. Not included
- User authentication/login system.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| None | Requested directly by user. |

## 8. Change log
- v1 (2026-12-17): first version
