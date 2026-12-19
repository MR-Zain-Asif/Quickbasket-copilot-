# Tasks: Ticket triage (Bonus)

- Plan: specs/04-ticket-triage/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (R19–R23): Write failing tests in `tests/test_triage.py` | Files: `tests/test_triage.py` | Done when: `uv run pytest tests/test_triage.py` fails (red)
- [x] 2 (R19–R23): Implement `copilot/triage.py` | Files: `copilot/triage.py` | Done when: `tests/test_triage.py` passes (green)
- [x] 3 (R19): Add `triage` command to `copilot/cli.py` | Files: `copilot/cli.py` | Done when: `uv run python -m copilot.cli triage --help` works
- [x] Last: run `uv run pytest`, update `README.md`, tick all tasks, set spec status to Done | Done when: all tests are green
