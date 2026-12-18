# Plan: Frontend chat polish (Bonus 4)

- Spec: specs/05-frontend-polish/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Update `frontend/index.html` to replace the custom Markdown parser with `marked` + `DOMPurify` for bot replies while keeping `textContent` for user messages, switch the chat input from `<input>` to an auto-resizing `<textarea>` (`Enter` sends, `Shift+Enter` newline, disabled Send when empty/waiting), add a three-dot typing animation, tool-step pills, horizontal table scroll wrapper, `aria-live="polite"` on `#messages`, and a 380px responsive CSS pass using CSS variables. Update `copilot/api.py` to include `tool_steps` and `amount` in `/chat` & `/pending` responses without altering any guardrails or approval logic.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `frontend/index.html` | Changed | `marked` + `DOMPurify` rendering, textarea input, typing dots, tool steps, approval card, 380px responsive & a11y CSS |
| `copilot/api.py` | Changed | Include `tool_steps` and refund `amount` in `/chat` and `/pending` responses |
| `tests/test_api.py` | Changed | Verify `/chat` returns `tool_steps`, `/pending` includes `amount`, and `frontend/index.html` includes `DOMPurify` & `aria-live` |

## 3. Data
- `/chat` response: `{"thread_id": str, "reply": str, "tool_steps": list[str], "pending_approval": dict | None}`
- `/pending` item: `{"thread_id": str, "tool": str, "order_id": str, "sku": str, "reason": str, "amount": int}`

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `renderBotMarkdown(text)` (JS) | `string` | Sanitized DOM nodes via `DOMPurify.sanitize(marked.parse(text))` | UI-P1, UI-P2 |
| `updateSendState()` (JS) | input value & busy flag | Toggles `disabled` on Send button | UI-P5 |
| `showTypingIndicator(steps)` (JS) | optional `string[]` | Renders 3-dot loader and tool-step badges | UI-P3 |

## 5. Screens
- Customer Support Chat (max-width 640px bubbles, green user right, bot left, scrollable tables, textarea with `Enter`/`Shift+Enter`, 3-dot loader, friendly error banner).
- Refund Approval Card (item, `Rs` amount, Approve & Reject buttons with rejection reason prompt).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_UIP1_frontend_uses_marked_dompurify_and_a11y` | UI-P1, UI-P8 | `tests/test_api.py` |
| `test_UIP3_chat_returns_tool_steps` | UI-P3 | `tests/test_api.py` |
| `test_UIP4_pending_includes_refund_amount` | UI-P4 | `tests/test_api.py` |

## 7. Risks
- Loading `marked` / `DOMPurify` from a CDN could fail offline; mitigate by vendoring or providing a graceful fallback when offline.
- `DOMPurify` stripping table tags if misconfigured; verify `table`, `thead`, `tbody`, `tr`, `th`, `td` are allowed while `script` and `on*` attributes are stripped.
