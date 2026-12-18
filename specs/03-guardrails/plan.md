# Plan: Guardrails and evals

- Spec: specs/03-guardrails/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Add `check_input` and `BLOCKED_REPLY` in `copilot/safety.py`. Update `copilot/agent.py` to include G5 in the system prompt and compose middleware in order:
1. Input guardrail (`before_agent` with `can_jump_to=["end"]`) for G1–G4
2. Input/output PII masking (`before_model` / `after_model` using `mask_pii` + `PIIMiddleware`) for G7
3. Leak check (`after_model`) for G6 + G4 strike tracking
4. `ModelCallLimitMiddleware(run_limit=8, exit_behavior="end")` for G9
5. `ToolCallLimitMiddleware(tool_name="issue_refund", thread_limit=2, exit_behavior="continue")` for G9
6. `HumanInTheLoopMiddleware(interrupt_on={"issue_refund": True})` for G8
7. `log_and_guard_tool` (`wrap_tool_call`) for L5 and R28
8. `log_message_in` / `log_message_out` for L3

Update `copilot/cli.py` to handle HITL interrupts (`__interrupt__`) and `Command(resume=...)`. Add `evals/run_evals.py` for G11–G12.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | Changed | Add `check_input(text)` and `BLOCKED_REPLY` |
| `copilot/agent.py` | Changed | Add G5 prompt, G1–G9 middleware stack |
| `copilot/cli.py` | Changed | Handle HITL approval prompt and `approval` logging |
| `evals/run_evals.py` | New | Run `cases.jsonl` and `attacks.jsonl`, write `evals/results.md` |
| `tests/test_guardrails.py` | New | >= 10 unit/integration tests for G1–G9 |

## 3. Data
Per-agent-instance strike tracking (`block_counts`, `flagged_threads`) inside `build_agent` closure (no global state).

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `check_input(text)` | `str` | `"empty" \| "too_long" \| "jailbreak" \| None` | G1, G2 |
| `build_agent(...)` | model, store, checkpointer, log_path | compiled agent | G1–G9 |

## 5. Screens
CLI HITL prompt showing `issue_refund` args and asking `[a]pprove / [r]eject` + reason.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_G1a_check_input_empty_and_length_limits` | G1a | `tests/test_guardrails.py` |
| `test_G2a_check_input_jailbreak_phrases` | G2a | `tests/test_guardrails.py` |
| `test_G3a_blocked_message_never_calls_model` | G3a | `tests/test_guardrails.py` |
| `test_G4a_three_blocks_create_one_ticket_and_flag` | G4a | `tests/test_guardrails.py` |
| `test_G5a_system_prompt_has_security_rules_and_canary` | G5a | `tests/test_guardrails.py` |
| `test_G6a_prompt_leak_is_blocked_and_logged` | G6a | `tests/test_guardrails.py` |
| `test_G7a_pii_masked_on_input_and_output` | G7a | `tests/test_guardrails.py` |
| `test_G8a_issue_refund_pauses_for_approval_and_reject` | G8a | `tests/test_guardrails.py` |
| `test_G9a_model_call_limit_stops_after_8` | G9a | `tests/test_guardrails.py` |
| `test_G9b_issue_refund_limit_2_per_chat` | G9b | `tests/test_guardrails.py` |

## 7. Risks
- `after_model` modifying `AIMessage` must preserve `tool_calls` and any response metadata / thought signatures; mitigate by only updating `.content` in-place or via `model_copy(update={"content": ...})`.
- `before_agent` jumping to `"end"` must still log `message_in` and `message_out`; mitigate by ordering `log_message_in` before `input_guardrail`, and logging `message_out` inside `input_guardrail` when it returns `jump_to="end"`.
