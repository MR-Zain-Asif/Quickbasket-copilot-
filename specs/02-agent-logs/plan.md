# Plan: Support chat agent and logs

- Spec: specs/02-agent-logs/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Implement JSON Lines logging and summary aggregation in `copilot/logs.py` using `mask_pii` recursively on all logged fields. Implement `build_agent` in `copilot/agent.py` using LangChain 1.x `create_agent`, 5 `@tool` wrappers around `Store`, `InMemorySaver` checkpointer, and middleware (`before_agent`, `after_agent`, `wrap_tool_call`) for logging and R28 error handling. Implement the terminal interface in `copilot/cli.py` using `argparse`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/logs.py` | New | `log_event` and `summarize_logs` (L1–L7) |
| `copilot/agent.py` | New | `TOOL_NAMES`, 5 store tools, `build_agent` with middleware (R24–R29) |
| `copilot/cli.py` | New | `chat` and `logs` CLI commands (R27, L8) |
| `tests/test_logs.py` | New | Unit tests for `log_event` and `summarize_logs` |
| `tests/test_agent.py` | New | Integration tests for `build_agent` with `FakeChatModel` |

## 3. Data
JSON Lines in `logs/copilot.jsonl` (or custom `log_path`).

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `log_event(path, event, level="INFO", **fields)` | `str \| Path, str, str, Any` | `dict` | L1–L6 |
| `summarize_logs(path)` | `str \| Path` | `dict[str, int]` | L7 |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | model, Store, checkpointer, path | compiled agent | R24–R29 |

## 5. Screens
Terminal CLI (`python -m copilot.cli chat`, `python -m copilot.cli logs [--last N]`).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_L1a_log_event_writes_jsonl_and_creates_dirs` | L1a | `tests/test_logs.py` |
| `test_L4a_log_event_masks_nested_pii_and_truncates` | L4a | `tests/test_logs.py` |
| `test_L7a_summarize_logs_counts_and_missing_file` | L7a | `tests/test_logs.py` |
| `test_R24a_agent_has_exact_five_tools` | R24a | `tests/test_agent.py` |
| `test_R25a_agent_system_prompt_includes_policies` | R25a | `tests/test_agent.py` |
| `test_R26a_agent_remembers_same_thread_isolates_others` | R26a | `tests/test_agent.py` |
| `test_R28a_broken_tool_does_not_crash_and_logs_error` | R28a | `tests/test_agent.py` |
| `test_L5a_agent_logs_messages_and_tool_calls` | L5a | `tests/test_agent.py` |

## 7. Risks
- Tool exceptions crashing LangGraph if not caught inside `wrap_tool_call`; mitigate by catching `Exception` in `wrap_tool_call`, logging `error` + `tool_call(ok=False)`, and returning a `ToolMessage`.
