# Feature 10: Gemini-Style Live Talk (Edge TTS Male English)

## Summary
Replace the inline mic/live-toggle buttons with a dedicated **Live Talk** mode inspired by Gemini Live:
- One-click **Live Talk** button opens a clean voice conversation overlay (`Listening...` → `Thinking...` → `Speaking...`).
- Single-round-trip `POST /live-talk` endpoint runs the agent and synthesizes Edge TTS (`en-US-AndrewNeural` English male conversational voice) in one request for minimum latency.
- Fast auto-send on short speech pause (~800ms) and automatic mic resume after the assistant finishes speaking.
