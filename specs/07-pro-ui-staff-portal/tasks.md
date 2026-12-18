# Tasks: Professional UI, Separate Staff Refund Approval & Triage Portal

- Plan: specs/07-pro-ui-staff-portal/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (UI-1–UI-3): Write failing tests in `tests/test_api.py` for `/pending`, `/triage`, and polite pending reply | Files: `tests/test_api.py` | Done when: `uv run pytest tests/test_api.py` fails (red)
- [x] 2 (UI-1–UI-3): Update `copilot/api.py` with `/pending`, `/triage`, and polite pending reply | Files: `copilot/api.py` | Done when: `tests/test_api.py` passes (green)
- [x] 3 (UI-4): Redesign `frontend/index.html` with Customer Chat + Staff Portal | Files: `frontend/index.html` | Done when: UI serves cleanly and all tests pass
- [x] Last: run `uv run pytest`, tick all tasks, set spec status to Done | Done when: all tests are green
