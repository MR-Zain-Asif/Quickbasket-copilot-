# Tasks: Tighter Security & 5 New Portal Features

- Plan: specs/08-security-and-5-features/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (SEC-1..3, FEAT-1..5): Write failing tests in `tests/test_guardrails.py` and `tests/test_api.py` | Done when: new tests fail (red)
- [x] 2 (SEC-1, SEC-2): Harden `copilot/safety.py` and `copilot/agent.py` | Done when: `tests/test_guardrails.py` passes (green)
- [x] 3 (SEC-3, FEAT-1..5): Update `copilot/api.py` with security headers, rate limit, and 5 new endpoints | Done when: `tests/test_api.py` passes (green)
- [x] 4 (UI): Redesign `frontend/index.html` into SaaS-grade Customer & Staff Portal | Done when: all 5 features & views work cleanly
- [x] Last: run `uv run pytest`, tick all tasks, set spec status to Done | Done when: all tests are green
