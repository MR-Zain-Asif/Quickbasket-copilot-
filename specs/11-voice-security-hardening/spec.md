# Feature 11: Voice & Chat Security Hardening + Low-Latency Async Pipeline

## Summary
Ensure **all** store features (order tracking, product search, refund eligibility, staff-approved refunds, ticket creation) work seamlessly over both **Chat** and **Live Talk**, with maximum defense-in-depth guardrails and non-blocking async execution:
- **S1 (Jailbreak & Prompt Injection Defense):** Every voice transcript and chat message passes through `check_input` + `GuardrailMiddleware` before reaching the model.
- **S2 (PII Redaction Defense-in-Depth):** Both `transcript` and `reply` are passed through `mask_pii()` before being returned or spoken via TTS, ensuring phone numbers, CNICs, emails, and card numbers are never exposed.
- **S3 (Non-Blocking Voice Pipeline):** `POST /voice-chat` runs STT, agent execution, and TTS via `asyncio.to_thread` so the FastAPI event loop stays responsive.
