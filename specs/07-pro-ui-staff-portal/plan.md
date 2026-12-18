# Plan: Professional UI, Separate Staff Refund Approval & Triage Portal

- Spec: specs/07-pro-ui-staff-portal/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Extend `copilot/api.py` (`create_app`) to store structured pending approval metadata per `thread_id` (scoped inside `create_app`, no global state), return a polite customer-facing `reply` when `pending_approval` is triggered, and expose `GET /pending` and `POST /triage`. Redesign `frontend/index.html` with a clean two-tab layout (Customer Support Chat + Staff Portal) with quick-action chips, formatted cards, and XSS-safe DOM rendering.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/api.py` | Changed | Add `GET /pending`, `POST /triage`, polite customer message on pending refund |
| `frontend/index.html` | Changed | Professional two-tab Customer Chat + Staff Portal UI |
| `tests/test_api.py` | Changed | Tests for `/pending`, `/triage`, and customer-facing pending reply |

## 3. Data
`pending_approvals: dict[str, dict[str, Any]]` scoped inside `create_app`.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `pending()` | none | `{"pending": list[dict]}` | UI-1 |
| `triage(TriageRequest)` | `{"message": str}` | `TicketTriage` dict | UI-3 |

## 5. Screens
- Customer Chat tab: QuickBasket branded chat with quick-action chips and polite refund-review status.
- Staff Portal tab: Pending Refunds queue, Ticket Triage tool, and Audit Log table.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_UI1_pending_endpoint_lists_and_clears_approvals` | UI-1, UI-2 | `tests/test_api.py` |
| `test_UI3_triage_endpoint_returns_structured_output` | UI-3 | `tests/test_api.py` |

## 7. Risks
- Breaking existing `test_API3_chat_and_approve_refund_flow`; keep `pending_approval` field intact while adding polite `reply`.
