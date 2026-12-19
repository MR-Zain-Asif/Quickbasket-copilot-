# Tasks: Store tools and privacy

- Plan: specs/01-store-tools/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (R1–R18): Write failing tests in `tests/test_store.py` for all acceptance criteria | Files: `tests/test_store.py` | Done when: `uv run pytest tests/test_store.py` fails (red)
- [x] 2 (R5): Implement `mask_pii` in `copilot/safety.py` | Files: `copilot/safety.py` | Done when: `mask_pii` tests pass
- [x] 3 (R1–R18): Implement `normalize_order_id` and `Store` in `copilot/store.py` | Files: `copilot/store.py` | Done when: all `tests/test_store.py` tests pass (green)
- [x] Last: run `uv run pytest`, tick all tasks, set spec status to Done | Done when: all tests are green
