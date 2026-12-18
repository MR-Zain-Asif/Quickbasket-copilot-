"""Voice helpers (Groq Whisper STT and Edge TTS) for QuickBasket Live Assistant."""

import asyncio
import concurrent.futures
import os
from dotenv import load_dotenv
import edge_tts
from groq import Groq

DEFAULT_VOICE = "en-US-AndrewNeural"
WHISPER_MODEL = "whisper-large-v3-turbo"


def transcribe_audio(audio_bytes: bytes, filename: str = "audio.webm") -> str:
    """Transcribe English audio bytes to text using Groq Whisper."""
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing. Set it in your .env file.")
    client = Groq(api_key=api_key)
    result = client.audio.transcriptions.create(
        file=(filename, audio_bytes),
        model=WHISPER_MODEL,
        language="en",
    )
    return str(getattr(result, "text", result)).strip()


async def _synthesize_async(text: str, voice: str) -> bytes:
    communicate = edge_tts.Communicate(text, voice)
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def synthesize_speech(text: str, voice: str = DEFAULT_VOICE) -> bytes:
    """Convert reply text to MP3 bytes using Edge TTS (English male conversational voice)."""
    if not text.strip():
        return b""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_synthesize_async(text, voice))
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, _synthesize_async(text, voice)).result()
