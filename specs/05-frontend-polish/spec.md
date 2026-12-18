# Spec: Frontend chat polish (Bonus 4)

- Feature: 05 Frontend polish
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket customers and staff need a polished, accessible, mobile-friendly chat interface that safely renders rich Markdown replies (bold, lists, scrollable tables), shows typing and tool-step feedback, handles refund approvals cleanly, and never exposes raw errors or API keys.

## 2. User stories
- As a customer, I want bot replies formatted cleanly with bold text, bullet lists, and scrollable tables, so policies and order details are easy to read on desktop and mobile.
- As a customer, I want a three-dot typing indicator and optional tool-step indicator while waiting, `Enter` to send, `Shift+Enter` for a new line, and a friendly message if the server is unreachable.
- As staff, I want pending refund approvals displayed as a clear card with item, amount, and Approve / Reject actions (where Reject asks for a reason).
- As any user, I want light and dark themes, keyboard accessibility, and readable layout at 380px width.

## 3. Rules
- **UI-P1:** Bot replies are rendered from Markdown (bold, bullets, tables) and always sanitized before insertion into the page; user messages are rendered as plain text only.
- **UI-P2:** Chat bubbles place user messages on the right (green) and bot messages on the left, with max width 640px, comfortable line height, and horizontally scrollable tables on narrow screens.
- **UI-P3:** A three-dot typing indicator is shown while waiting for a reply, along with tool steps (e.g., "using get_order") when provided by the backend.
- **UI-P4:** A refund awaiting staff approval is shown as a card displaying item, amount, and Approve / Reject buttons (Reject prompts for a reason).
- **UI-P5:** The chat auto-scrolls to the newest message; `Enter` sends, `Shift+Enter` inserts a new line, and the Send button is disabled while waiting or when the input is empty.
- **UI-P6:** Both light and dark themes are styled cleanly using theme variables.
- **UI-P7:** If the backend is down or returns an error, a friendly error message is shown; raw stack traces or technical errors are never displayed.
- **UI-P8:** The layout works cleanly at 380px width and includes basic accessibility (form labels, visible focus outlines, and `aria-live` on the message list).
- **Invariants:** The frontend talks only to our backend, no API key is ever sent to or stored in the browser, and all existing guardrails and approval rules work exactly as before.

## 4. Acceptance criteria
- **UI-P1a:** Given a bot reply with `**Delivery fee**`, bullets, and a table, when displayed, then it renders as formatted bold text, list items, and a table; given a reply with `<script>alert(1)</script>`, when displayed, then the script tag is stripped and never executes; given a user message with `<b>hi</b>`, when displayed, then it appears literally as `<b>hi</b>`.
- **UI-P2a:** Given a conversation on desktop and on a 380px screen, when messages and wide tables render, then user bubbles align right (green), bot bubbles align left, bubble width never exceeds 640px, and wide tables scroll sideways inside the bubble without breaking page layout.
- **UI-P3a:** Given a user submits a message, when the request is in flight, then a three-dot typing indicator is visible (and any tool steps returned by the backend are shown) until the reply arrives.
- **UI-P4a:** Given a chat turn that pauses for refund approval, when the approval card appears, then it shows the item, refund amount, Approve button, and Reject button (which asks for a rejection reason before submitting).
- **UI-P5a:** Given the message input box is empty or a request is in flight, when the user views or presses `Enter`, then Send is disabled; when text is entered and `Enter` is pressed, the message sends and the list auto-scrolls to the bottom; when `Shift+Enter` is pressed, a newline is inserted instead of sending.
- **UI-P6a:** Given the user toggles between light and dark themes, when switched, then all bubbles, tables, inputs, and cards remain legible with proper contrast.
- **UI-P7a:** Given the backend is unreachable or returns a 500 error, when a message is sent, then a friendly retry message is shown and no raw error text or stack trace appears.
- **UI-P8a:** Given a 380px viewport and keyboard-only navigation, when tabbing through controls and receiving replies, then all inputs/buttons have labels and visible focus outlines, the message container announces updates via `aria-live`, and no horizontal page overflow occurs.

## 5. Edge cases
- **Very long reply:** A 2,000+ character reply wraps cleanly within the 640px max-width bubble without overflowing or hiding the input bar.
- **Reply containing `<script>` or `onerror=`:** Sanitization strips all executable tags/attributes while keeping safe formatted text intact.
- **Empty reply:** If the backend returns an empty reply string (and no pending approval), a safe fallback message is shown instead of an empty bubble.

## 6. Not included
- Real-time WebSocket token streaming (word-by-word streaming is disallowed because output guardrails must run first).
- User authentication / login accounts or persistent browser storage of chat history.
- Changing any backend guardrail rules (`G1`–`G10`), store rules (`R1`–`R18`), or API key handling.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Should the refund approval card appear inside the Staff Portal only, or also inline in chat when testing as staff? | Staff Portal tab shows the approval card (item, amount, Approve/Reject with reason); customer chat shows polite team-review message. Vendor `marked` and `DOMPurify` locally for offline security. |

## 8. Change log
- v1 (2026-12-17): first version
