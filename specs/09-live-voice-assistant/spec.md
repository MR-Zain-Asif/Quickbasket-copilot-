# Feature 09: QuickBasket Live Assistant (Voice + Chat)

## Summary
Add a **QuickBasket Live Assistant** mode to the web UI where customers can seamlessly **chat by text or talk by voice** in English, powered by:
- **Speech-to-Text (STT):** Groq Whisper (`whisper-large-v3-turbo`)
- **Agent & Guardrails:** Existing `build_agent` + `GuardrailMiddleware` + `HumanInTheLoopMiddleware` + `mask_pii`
- **Text-to-Speech (TTS):** Edge TTS (`edge-tts`) with a conversational English male voice (`en-US-AndrewNeural` or `en-US-GuyNeural`)

## Requirements
- **V1 (Voice Chat Endpoint):** `POST /voice-chat` accepts an audio file (`multipart/form-data`) and optional `thread_id`, transcribes it via Groq Whisper, runs it through the exact same guardrails and agent pipeline as `/chat`, and returns JSON `{thread_id, transcript, reply, audio_base64, pending_approval}`.
- **V2 (TTS Endpoint / Helper):** `copilot/voice.py` provides `transcribe_audio(audio_bytes, filename)` and `synthesize_speech(text, voice="en-US-AndrewNeural")` returning MP3 bytes.
- **V3 (Guardrails & Safety):** Transcribed text goes through `check_input`, `mask_pii`, `GuardrailMiddleware`, and `HumanInTheLoopMiddleware`. Blocked or empty transcripts never reach the model.
- **V4 (Live Assistant UI):** [frontend/index.html](file:///home/zain/Documents/Quickbasket-copilot--main/frontend/index.html) includes a **Live Voice** toggle/mic button:
  - Users can type text OR click the mic to speak.
  - Auto-plays the assistant's English male voice reply.
  - Optional "Live Conversation" mode: automatically listens again after the assistant finishes speaking (with silence detection / stop button).
- **V5 (Offline Tests):** All tests in `tests/test_voice.py` mock STT/TTS and use `FakeChatModel` — zero network calls and zero API keys required.
