# Plan: FastAPI backend and frontend (Bonus)

- Spec: specs/05-api-frontend/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Create `create_app(model=None, store=None, log_path="logs/copilot.jsonl")` in `copilot/api.py` (with `app = create_app()` at module level for uvicorn). Lazily initialize `get_model()` on first request if `model is None` so tests and imports never require `.env`. Serve `frontend/index.html` at `/` and expose `/health`, `/chat`, `/approve`, `/logs`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/api.py` | New | FastAPI app with `/health`, `/chat`, `/approve`, `/logs`, `/` |
| `frontend/index.html` | New | Web chat UI with staff approval card and log summary |
| `tests/test_api.py` | New | FastAPI `TestClient` tests using `FakeChatModel` |

## 3. Data
In-memory `pending_threads: set[str]` scoped inside `create_app` (no global state).

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `create_app(model=None, store=None, log_path=...)` | optional model, store, path | `FastAPI` | Same guardrails & logs |

## 5. Screens
`frontend/index.html` served at `http://127.0.0.1:8000/`.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_API1_health_and_frontend_served` | API-1, API-5 | `tests/test_api.py` |
| `test_API2_chat_enforces_guardrails` | API-2 | `tests/test_api.py` |
| `test_API3_chat_and_approve_refund_flow` | API-3 | `tests/test_api.py` |
| `test_API4_logs_endpoint_returns_summary` | API-4 | `tests/test_api.py` |

## 7. Risks
- Importing `copilot.api` in tests must not call `get_model()`; mitigate by lazy-loading `get_model()` inside `_ensure_agent()`.
