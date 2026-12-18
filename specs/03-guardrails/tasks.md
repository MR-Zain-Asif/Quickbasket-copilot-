# Tasks: Guardrails and evals

- Plan: specs/03-guardrails/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (G1–G9): Write failing tests in `tests/test_guardrails.py` | Files: `tests/test_guardrails.py` | Done when: `uv run pytest tests/test_guardrails.py` fails (red)
- [x] 2 (G1, G2): Implement `check_input` and `BLOCKED_REPLY` in `copilot/safety.py` | Files: `copilot/safety.py` | Done when: G1/G2 tests pass
- [x] 3 (G3–G9): Add G5 prompt and G1–G9 middleware to `copilot/agent.py` | Files: `copilot/agent.py` | Done when: all `tests/test_guardrails.py` tests pass (green)
- [x] 4 (G8): Update `copilot/cli.py` for HITL refund approval | Files: `copilot/cli.py` | Done when: CLI handles `__interrupt__` and logs `approval`
- [x] 5 (G11–G12): Implement `evals/run_evals.py` | Files: `evals/run_evals.py` | Done when: eval runner imports and formats `evals/results.md`
- [x] Last: run `uv run pytest`, update `README.md`, tick all tasks, set spec status to Done | Done when: all tests are green
