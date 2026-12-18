# Plan: Ticket triage (Bonus)

- Spec: specs/04-ticket-triage/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Define `TicketTriage` (Pydantic `BaseModel`), `apply_priority_rules`, and `triage_message` in `copilot/triage.py`. Use `re` word-boundary patterns for safety (R21), legal/public (R22), and order ID extraction (R20), plus `mask_pii` and 120-char single-line clamping (R23). Add `triage` subcommand to `copilot/cli.py`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/triage.py` | New | `TicketTriage`, `apply_priority_rules`, `triage_message` |
| `copilot/cli.py` | Changed | Add `triage "message"` subcommand |
| `tests/test_triage.py` | New | >= 6 unit tests for R19–R23 |

## 3. Data
`TicketTriage` Pydantic model with `category`, `priority`, `language`, `order_id`, `summary`, `needs_human`.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `apply_priority_rules(triage, text)` | `TicketTriage, str` | `TicketTriage` | R20–R23 |
| `triage_message(text, model)` | `str, BaseChatModel` | `TicketTriage` | R19 |

## 5. Screens
CLI: `uv run python -m copilot.cli triage "message"`.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_R19a_ticket_triage_schema_validation` | R19a | `tests/test_triage.py` |
| `test_R19b_triage_message_calls_structured_output` | R19b | `tests/test_triage.py` |
| `test_R20a_extracts_order_id_from_message` | R20a | `tests/test_triage.py` |
| `test_R21a_safety_words_force_urgent_and_human` | R21a | `tests/test_triage.py` |
| `test_R22a_legal_words_upgrade_to_high_and_human` | R22a | `tests/test_triage.py` |
| `test_R23a_summary_single_line_max_120_chars` | R23a | `tests/test_triage.py` |

## 7. Risks
- Some models return slightly different casing; Pydantic literals + clear system prompt mitigate this.
