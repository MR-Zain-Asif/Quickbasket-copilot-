# Spec: FastAPI backend and frontend (Bonus)

- Feature: 05 FastAPI backend and frontend
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket staff and customers need a web interface backed by a FastAPI server that enforces the exact same guardrails, logging, and staff refund approval flow as the terminal CLI, without exposing any API keys to the browser.

## 2. User stories
- As a customer, I want to chat with QuickBasket Support in a web browser and start a new conversation anytime.
- As staff, I want to approve or reject pending `issue_refund` requests directly in the web UI and view the log summary.
- As QuickBasket, I want the backend to run the exact same guardrails, PII masking, and JSONL logging as the CLI, with zero API keys sent to the browser.

## 3. Rules
- Backend lives in `copilot/api.py` and runs via `uv run uvicorn copilot.api:app --reload`.
- Frontend lives in `frontend/` and talks only to our backend.
- API and frontend must use the exact same `build_agent` guardrails, logs, and staff approval as the chat—never bypass them.
- API key never goes to the browser.
- Tests use `FakeChatModel` and `TestClient` with no `.env` or network.

## 4. Acceptance criteria
- **API-1:** `GET /health` returns `200` and `{"ok": true}`.
- **API-2:** `POST /chat` runs through `build_agent` guardrails (blocked jailbreak returns `BLOCKED_REPLY` without calling the model).
- **API-3:** `POST /chat` triggering `issue_refund` returns `pending_approval` without executing the refund; `POST /approve` logs `approval` and resumes the agent (`approve` issues refund, `reject` does not).
- **API-4:** `GET /logs` returns the `summarize_logs` counts.
- **API-5:** `GET /` serves the frontend HTML page with no API keys.

## 5. Edge cases
- Missing `thread_id` in `POST /chat` generates a new one.
- `POST /approve` on a thread with no pending interrupt returns HTTP 400.

## 6. Not included
- Real authentication or database persistence.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| None | Follows `AGENTS.md` bonus rules. |

## 8. Change log
- v1 (2026-12-17): first version
