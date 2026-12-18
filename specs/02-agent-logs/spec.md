# Spec: Support chat agent and logs

- Feature: 02 Support chat agent and logs
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket needs an AI support copilot that uses the 5 store tools, follows store policies, remembers conversation history per chat, handles tool errors gracefully, and logs all activity in JSON Lines without exposing personal data.

## 2. User stories
- As a customer/staff member, I want the copilot to look up orders, search products, check/issue refunds, and create tickets using real store data, so that answers are accurate.
- As staff, I want to chat with the copilot in the terminal, see which tools it is using, start new chats (`new`), and exit (`exit`).
- As staff, I want every message, tool call, and error logged in JSON Lines with PII masked, and a terminal command to view the summary and recent log lines.

## 3. Rules
- **R24:** The copilot has exactly 5 tools: `get_order`, `find_products`, `check_refund`, `issue_refund`, `create_ticket`.
- **R25:** Instructions include store policies (`data/policies.md`), using tools for every order fact, checking refund eligibility before promising, replying in the customer's language (English, Urdu, or Roman Urdu), staying on QuickBasket topics, and creating a ticket when unable to solve.
- **R26:** Remembers earlier messages in the same chat (`thread_id`); separate chats share nothing.
- **R27:** Terminal chat shows tool steps while working, prints the reply only at the end, supports `new` (new chat) and `exit` (stop).
- **R28:** If a tool raises an error, the copilot catches it, logs the error, and returns a safe message so the chat never crashes.
- **R29:** The AI model is passed in (created from settings); no model or API key is hard-coded.
- **L1–L2:** JSON Lines log file; every line has `time`, `level`, `event`, and `thread_id` (when in a chat).
- **L3:** Events: `message_in`, `message_out`, `tool_call`, `approval`, `guardrail_blocked`, `prompt_leak_blocked`, `chat_flagged`, `error`.
- **L4:** PII is masked in every log line (including nested dicts/lists); message `text` truncated to 500 chars (`guardrail_blocked` to 200 chars).
- **L5:** Each `tool_call` logs `tool`, `args` (masked), `ok` (bool), `ms` (milliseconds).
- **L6:** Staff `approval` logs `tool`, `decision` (`approve`, `reject`, `auto`), `reason`.
- **L7:** Log summary counts `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, `errors`. Missing file returns all zeros.
- **L8:** Staff can view the summary (`logs`) and last N lines (`logs --last 20`) from the terminal.

## 4. Acceptance criteria
- **R24a:** Given `build_agent`, then it exposes exactly the 5 tools in `TOOL_NAMES`.
- **R25a:** Given `build_agent`, then the system message sent to the model includes QuickBasket store policies.
- **R26a:** Given two turns on the same `thread_id`, then the second turn receives the first turn's history; a different `thread_id` does not.
- **R28a:** Given a tool that raises an exception, when the agent runs it, then the chat does not crash and logs an `error` event and a `tool_call` with `ok=False`.
- **L1a:** Given `log_event`, when called with a nested path, then it creates parent directories and writes valid JSON Lines with `time`, `level`, `event`.
- **L4a:** Given `log_event` with PII in strings, dicts, and lists, and `text` > 500 chars, then PII is masked and `text` is truncated to 500 chars.
- **L5a:** Given a tool call during agent execution, then a `tool_call` event is logged with `tool`, `args`, `ok`, and `ms`.
- **L7a:** Given a log file with mixed events (and given a missing log file), `summarize_logs` returns exact counts (or all zeros).

## 5. Edge cases
- Missing log file when running `summarize_logs` or `cli logs`.
- Tool returning an error or raising an unexpected exception.
- Empty `thread_id` when logging non-chat events.

## 6. Not included
- Guardrail middleware (G1–G9), human-in-the-loop approval interrupt, and evals (Feature 3).

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| None | All rules specified in `CLIENT-BRIEF.md` and `TECH-REQUIREMENTS.md`. |

## 8. Change log
- v1 (2026-12-17): first version
