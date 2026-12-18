# Tasks: Frontend chat polish (Bonus 4)

- Plan: specs/05-frontend-polish/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (UI-P1, UI-P3, UI-P4, UI-P8): Write failing tests in `tests/test_api.py` for `tool_steps`, refund `amount` in `/pending`, `DOMPurify`/`marked` usage, and `aria-live` | Files: `tests/test_api.py` | Done when: `uv run pytest tests/test_api.py` fails on the new tests (red)
- [x] 2 (UI-P3, UI-P4): Update `copilot/api.py` to return `tool_steps` in `/chat` and refund `amount` in `/pending` | Files: `copilot/api.py` | Done when: `test_UIP3` and `test_UIP4` pass
- [x] 3 (UI-P1, UI-P2): Add `marked` + `DOMPurify` Markdown rendering (with `textContent` for user messages), 640px max-width green/neutral bubbles, and horizontally scrollable tables in `frontend/index.html` | Files: `frontend/index.html` | Done when: Markdown, tables, and `<script>` sanitization pass manual check
- [x] 4 (UI-P3, UI-P4, UI-P5, UI-P7): Add three-dot typing indicator, tool-step display, refund approval card (with item, amount, and Reject reason), `<textarea>` (`Enter`/`Shift+Enter`, disabled Send), auto-scroll, and friendly error state | Files: `frontend/index.html` | Done when: all interactive chat & approval states work cleanly
- [x] 5 (UI-P6, UI-P8): Polish light/dark CSS variables, 380px mobile responsiveness, form labels, focus outlines, and `aria-live` on `#messages` | Files: `frontend/index.html` | Done when: 380px viewport has zero horizontal overflow and keyboard navigation works
- [x] Last: run `uv run pytest -v`, tick all tasks, set spec status to Done | Done when: all tests are green
