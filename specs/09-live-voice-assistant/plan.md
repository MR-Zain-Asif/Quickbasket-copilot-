# Plan: QuickBasket Live Assistant (Voice + Chat)

## Architecture
1. **New module `copilot/voice.py`:**
   - `transcribe_audio(audio_bytes: bytes, filename: str = "audio.webm") -> str` using `groq.Groq` (`whisper-large-v3-turbo`).
   - `synthesize_speech(text: str, voice: str = "en-US-AndrewNeural") -> bytes` using `edge_tts.Communicate`.
2. **Backend `copilot/api.py`:**
   - Add `POST /voice-chat` (accepts `UploadFile` + optional `thread_id` form field).
   - Reuse the same agent invocation, `pending_approvals`, `check_input`, and `log_event` logic as `POST /chat`.
   - Return `{thread_id, transcript, reply, audio_base64, pending_approval}`.
3. **Frontend `frontend/index.html`:**
   - Add Mic button + "Live Voice" mode toggle in the chat composer.
   - Record audio with `MediaRecorder`, send to `/voice-chat`, show transcript as user message, show reply as bot message, and play `audio_base64` MP3.
4. **Tests `tests/test_voice.py`:**
   - Test `POST /voice-chat` with mocked `transcribe_audio` and `synthesize_speech` + `FakeChatModel`.
   - Test empty/blocked transcript handling and refund approval flow over voice.
