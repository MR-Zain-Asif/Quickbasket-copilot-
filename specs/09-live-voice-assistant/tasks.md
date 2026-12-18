# Tasks: QuickBasket Live Assistant (Voice + Chat)

- [x] **T1:** Install `edge-tts` and `python-multipart` (`uv add edge-tts python-multipart`) after user confirmation.
- [x] **T2:** Write failing tests in `tests/test_voice.py` for `POST /voice-chat` (happy path, guardrails block, refund approval).
- [x] **T3:** Implement `copilot/voice.py` (`transcribe_audio`, `synthesize_speech` with `en-US-AndrewNeural`).
- [x] **T4:** Add `POST /voice-chat` to `copilot/api.py` reusing existing guardrails, logs, and `pending_approvals`.
- [x] **T5:** Add Mic button + Live Voice conversation mode to `frontend/index.html`.
- [x] **T6:** Run `uv run pytest` and verify all tests pass.
