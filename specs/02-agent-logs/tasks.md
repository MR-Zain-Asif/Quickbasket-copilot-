# Tasks: Support chat agent and logs

- Plan: specs/02-agent-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (L1–L7): Write failing tests in `tests/test_logs.py` | Files: `tests/test_logs.py` | Done when: `uv run pytest tests/test_logs.py` fails (red)
- [x] 2 (L1–L7): Implement `copilot/logs.py` | Files: `copilot/logs.py` | Done when: `tests/test_logs.py` passes (green)
- [x] 3 (R24–R29, L5): Write failing tests in `tests/test_agent.py` | Files: `tests/test_agent.py` | Done when: `uv run pytest tests/test_agent.py` fails (red)
- [x] 4 (R24–R29, L5): Implement `copilot/agent.py` | Files: `copilot/agent.py` | Done when: `tests/test_agent.py` passes (green)
- [x] 5 (R27, L8): Implement `copilot/cli.py` | Files: `copilot/cli.py` | Done when: `uv run python -m copilot.cli logs` runs cleanly
- [x] Last: run `uv run pytest`, tick all tasks, set spec status to Done | Done when: all tests are green
