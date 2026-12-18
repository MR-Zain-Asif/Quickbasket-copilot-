# Plan: Gemini-Style Live Talk

1. **Backend (`copilot/api.py`):**
   - Add `POST /live-talk` accepting `ChatRequest` (`{message, thread_id}`), running `_run_chat_turn`, synthesizing `en-US-AndrewNeural` MP3 via `synthesize_speech`, and returning `{thread_id, reply, audio_base64, pending_approval}` in one round-trip.
2. **Frontend (`frontend/index.html`):**
   - Remove `#micBtn` and `#liveVoiceBtn` from `#chatForm`.
   - Add a **Live Talk** button in the chat header and a Gemini-Live-style overlay with pulsing orb, live transcript preview, and **End Call** button.
3. **Tests (`tests/test_voice.py`):**
   - Add `test_LT1_live_talk_single_round_trip` verifying `POST /live-talk` returns `reply` + `audio_base64` in one call.
