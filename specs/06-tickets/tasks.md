# Tasks: Tickets, Handover and Staff Desk

- Plan: specs/06-tickets/plan.md

- [x] 1: Commit Feature 6 spec, plan, and tasks | Files: `specs/06-tickets/*` | Done when: committed
- [x] 2 (T1-T11): Write failing tests in `tests/test_tickets.py` | Files: `tests/test_tickets.py` | Done when: CLI test fails before implementation (red)
- [x] 3 (T11, T12): Add `staff` subcommands (`tickets`, `ticket`, `reply`, `status`, `approve`, `reject`) to `copilot/cli.py` | Files: `copilot/cli.py` | Done when: all `tests/test_tickets.py` pass (green)
- [x] Last: run `uv run pytest`, set spec status to Done, commit on `feature/06-tickets` | Done when: all tests are green
