# Plan: Voice & Chat Security Hardening

1. **Backend (`copilot/api.py`):**
   - Apply `mask_pii()` to `turn["reply"]` in `_run_chat_turn` and to `transcript` in `POST /voice-chat`.
   - Run `transcribe_audio`, `_run_chat_turn`, and `synthesize_speech` with `asyncio.to_thread` in `POST /voice-chat`.
2. **Tests (`tests/test_voice.py`):**
   - Add `test_S2_voice_chat_masks_pii_in_transcript_and_reply` verifying phone numbers in transcript/reply are masked as `[PHONE]`.
3. **Verification:**
   - Run `uv run pytest` and confirm all tests pass.
