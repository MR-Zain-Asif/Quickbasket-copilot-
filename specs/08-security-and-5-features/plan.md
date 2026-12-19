# Plan: Tighter Security & 5 New Portal Features

- Spec: specs/08-security-and-5-features/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Add `_EXTRA_INJECTION_PATTERNS` to `copilot/safety.py`, harden `output_guardrail` in `copilot/agent.py` for case-insensitive canary matching, and add security headers middleware, rate limiting, and the 5 new endpoints in `copilot/api.py`. Redesign `frontend/index.html` into a polished sidebar + workspace SaaS UI.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | Changed | Extra injection/delimiter patterns |
| `copilot/agent.py` | Changed | Case-insensitive canary leak check |
| `copilot/api.py` | Changed | Security headers, rate limit, `/orders`, `/products`, `/refund-check`, `/tickets`, `/logs/export` |
| `frontend/index.html` | Changed | SaaS-grade Customer + Staff Portal UI |
| `tests/test_guardrails.py` | Changed | `SEC-1`, `SEC-2` tests |
| `tests/test_api.py` | Changed | `SEC-3`, `FEAT-1`..`FEAT-5` tests |

## 3. Data
In-memory `rate_buckets` scoped inside `create_app`.

## 4. Functions
`get_order_endpoint`, `search_products_endpoint`, `refund_check_endpoint`, `list_tickets_endpoint`, `create_ticket_endpoint`, `export_logs_endpoint`.

## 5. Screens
Sidebar navigation with Customer Chat, Order Tracker, Product Catalog, Refund Checker, Staff Approvals, Tickets Board, Triage, and Audit Logs.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_SEC1_extra_injection_patterns_blocked` | SEC-1 | `tests/test_guardrails.py` |
| `test_SEC2_case_insensitive_canary_blocked` | SEC-2 | `tests/test_guardrails.py` |
| `test_SEC3_security_headers_and_rate_limit` | SEC-3 | `tests/test_api.py` |
| `test_FEAT1_to_FEAT5_new_portal_endpoints` | FEAT-1..5 | `tests/test_api.py` |

## 7. Risks
- False positives on extra injection patterns; keep patterns specific to prompt/delimiter attacks.
