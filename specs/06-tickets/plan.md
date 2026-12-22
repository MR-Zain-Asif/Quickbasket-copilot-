# Plan: Tickets, Handover and Staff Desk

- Spec: specs/06-tickets/spec.md

## 1. Approach
`copilot/tickets.py` was created in Feature 5 with `TicketDesk`, `detect_handover`, `approve_refund_ticket`, and `reject_refund_ticket`. In Feature 6, add the `staff` CLI subcommands (`tickets`, `ticket`, `reply`, `status`, `approve`, `reject`) to `copilot/cli.py` and write comprehensive unit + CLI tests (minimum 12 tests) in `tests/test_tickets.py`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/cli.py` | changed | Add `staff` subcommand group (`tickets`, `ticket`, `reply`, `status`, `approve`, `reject`) |
| `tests/test_tickets.py` | new | 13 offline tests for T1-T13 and CLI `staff` commands |

## 3. Data
SQLite `tickets` table at `DB_PATH` (`db/quickbasket.db`), `Store` at `DB_PATH` for refund approval persistence.

## 4. Functions
- CLI handlers in `copilot/cli.py` for `staff` subcommands using `TicketDesk(db_path)` and `Store(db_path=db_path)`.

## 5. Screens
Terminal: `uv run python -m copilot.cli staff ...`.

## 6. Test plan
13 tests in `tests/test_tickets.py` covering T1, T3, T4, T5, T6, T7, T10, T11, and CLI `staff` commands.

## 7. Risks
- Ensure `staff approve` uses the same `DB_PATH` for both `TicketDesk` and `Store` so approved refunds persist across CLI invocations.
