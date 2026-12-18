# Tasks: Voice & Chat Security Hardening

- [x] **T1:** Create `specs/11-voice-security-hardening/{spec.md, plan.md, tasks.md}`.
- [x] **T2:** Add `test_S2_voice_chat_masks_pii_in_transcript_and_reply` to `tests/test_voice.py`.
- [x] **T3:** Harden `copilot/api.py` with `mask_pii` defense-in-depth and `asyncio.to_thread` in `POST /voice-chat`.
- [x] **T4:** Run `uv run pytest` and verify all tests pass.
