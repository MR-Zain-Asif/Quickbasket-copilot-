"""FastAPI backend for QuickBasket Support Copilot using the same guardrails and logs as CLI."""

import asyncio
import base64
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command
from pydantic import BaseModel

from copilot.agent import build_agent
from copilot.config import get_model
from copilot.logs import log_event, summarize_logs
from copilot.safety import check_input, mask_pii
from copilot.store import Store
from copilot.triage import triage_message
from copilot.voice import synthesize_speech, transcribe_audio

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

PENDING_CUSTOMER_REPLY = (
    "Your refund request has been forwarded to our team. "
    "Our staff will review and process your refund shortly."
)


class ChatRequest(BaseModel):
    message: str
    thread_id: str | None = None


class TTSRequest(BaseModel):
    text: str


class ApproveRequest(BaseModel):
    thread_id: str
    decision: Literal["approve", "reject"]
    reason: str = ""


class TriageRequest(BaseModel):
    message: str


class RefundCheckRequest(BaseModel):
    order_id: str
    sku: str
    reason: str


class TicketCreateRequest(BaseModel):
    summary: str
    category: str
    priority: str
    order_id: str | None = None


def _extract_pending_approval(result: dict[str, Any]) -> dict[str, Any] | None:
    interrupts = result.get("__interrupt__")
    if not interrupts:
        return None
    first = interrupts[0]
    value = getattr(first, "value", first)
    if isinstance(value, dict):
        requests = value.get("action_requests", [])
        if requests:
            req = requests[0]
            return {
                "tool": req.get("name", "issue_refund"),
                "args": req.get("args", {}),
            }
    return {"tool": "issue_refund", "args": {}}


def _extract_reply(result: dict[str, Any]) -> str:
    messages = result.get("messages", [])
    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and msg.content:
            return str(msg.content)
    return ""


def _extract_tool_steps(result: dict[str, Any]) -> list[str]:
    messages = result.get("messages", [])
    start_idx = 0
    for i in range(len(messages) - 1, -1, -1):
        if isinstance(messages[i], HumanMessage):
            start_idx = i + 1
            break
    steps: list[str] = []
    for msg in messages[start_idx:]:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            for tc in msg.tool_calls:
                steps.append(f"using {tc['name']}")
    return steps


def create_app(
    model: BaseChatModel | None = None,
    store: Store | None = None,
    log_path: str | Path = "logs/copilot.jsonl",
    rate_limit: int = 30,
) -> FastAPI:
    """Create the FastAPI app with isolated state, security headers, rate limit, and full guardrails."""
    api = FastAPI(title="QuickBasket Support Copilot")
    resolved_log = (
        Path("/tmp/logs/copilot.jsonl")
        if os.getenv("VERCEL") and str(log_path) == "logs/copilot.jsonl"
        else Path(log_path)
    )
    log_file = resolved_log
    state: dict[str, Any] = {
        "agent": None,
        "model": model,
        "store": store,
    }
    pending_approvals: dict[str, dict[str, Any]] = {}
    rate_buckets: dict[str, list[float]] = {}

    def _get_store() -> Store:
        if state["store"] is None:
            state["store"] = Store()
        return state["store"]

    def _get_model() -> BaseChatModel:
        if state["model"] is None:
            state["model"] = get_model()
        return state["model"]

    def _get_agent() -> Any:
        if state["agent"] is None:
            state["agent"] = build_agent(
                model=_get_model(),
                store=_get_store(),
                log_path=log_file,
            )
        return state["agent"]

    def _check_rate_limit(request: Request) -> None:
        if rate_limit <= 0:
            return
        client_host = request.client.host if request.client else "unknown"
        now = time.monotonic()
        recent = [ts for ts in rate_buckets.get(client_host, []) if now - ts < 60.0]
        if len(recent) >= rate_limit:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please wait a minute and try again.",
            )
        recent.append(now)
        rate_buckets[client_host] = recent

    @api.middleware("http")
    async def add_security_headers(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @api.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        html_path = FRONTEND_DIR / "index.html"
        if not html_path.exists():
            return HTMLResponse("<h1>QuickBasket Support Copilot</h1>")
        return HTMLResponse(html_path.read_text(encoding="utf-8"))

    @api.get("/vendor/{filename}")
    def vendor_asset(filename: str) -> Response:
        if filename not in ("marked.min.js", "purify.min.js"):
            raise HTTPException(status_code=404, detail="Asset not found.")
        asset_path = FRONTEND_DIR / "vendor" / filename
        if not asset_path.exists():
            raise HTTPException(status_code=404, detail="Asset not found.")
        return Response(
            content=asset_path.read_text(encoding="utf-8"),
            media_type="application/javascript",
        )

    @api.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    def _run_chat_turn(message: str, thread_id: str | None) -> dict[str, Any]:
        resolved_thread = thread_id or uuid.uuid4().hex[:8]
        agent = _get_agent()
        cfg = {"configurable": {"thread_id": resolved_thread}}
        try:
            result = agent.invoke({"messages": [{"role": "user", "content": message}]}, config=cfg)
        except Exception as exc:
            log_event(
                log_file,
                "error",
                level="ERROR",
                thread_id=resolved_thread,
                where="api:chat",
                error=str(exc),
            )
            raise HTTPException(
                status_code=503,
                detail="The support service is temporarily busy. Please try again in a moment.",
            ) from exc
        tool_steps = _extract_tool_steps(result)

        pending = _extract_pending_approval(result)
        if pending is not None:
            args = pending.get("args", {})
            order_id = str(args.get("order_id", ""))
            sku = str(args.get("sku", ""))
            reason = str(args.get("reason", ""))
            chk = _get_store().check_refund(order_id, sku, reason)
            order = _get_store().get_order(order_id)
            item_name = sku
            if order:
                for line in order.get("items", []):
                    if str(line.get("sku", "")).upper() == sku.strip().upper():
                        item_name = str(line.get("name", sku))
                        break
            pending_approvals[resolved_thread] = {
                "thread_id": resolved_thread,
                "tool": pending.get("tool", "issue_refund"),
                "order_id": order_id,
                "sku": sku,
                "item_name": item_name,
                "amount": int(chk.get("amount", 0)),
                "reason": reason,
                "args": args,
            }
            return {
                "thread_id": resolved_thread,
                "reply": PENDING_CUSTOMER_REPLY,
                "tool_steps": tool_steps,
                "pending_approval": pending,
            }

        pending_approvals.pop(resolved_thread, None)
        return {
            "thread_id": resolved_thread,
            "reply": mask_pii(_extract_reply(result)),
            "tool_steps": tool_steps,
            "pending_approval": None,
        }

    @api.post("/chat")
    def chat(req: ChatRequest, request: Request) -> dict[str, Any]:
        _check_rate_limit(request)
        return _run_chat_turn(req.message, req.thread_id)

    @api.post("/tts")
    def tts(req: TTSRequest, request: Request) -> Response:
        _check_rate_limit(request)
        mp3_bytes = synthesize_speech(req.text)
        return Response(content=mp3_bytes, media_type="audio/mpeg")

    @api.post("/live-talk")
    def live_talk(req: ChatRequest, request: Request) -> dict[str, Any]:
        _check_rate_limit(request)
        turn = _run_chat_turn(req.message, req.thread_id)
        try:
            mp3_bytes = synthesize_speech(turn["reply"])
        except Exception:
            mp3_bytes = b""
        return {
            **turn,
            "audio_base64": base64.b64encode(mp3_bytes).decode("ascii"),
        }

    @api.post("/voice-chat")
    async def voice_chat(
        request: Request,
        audio: UploadFile = File(...),
        thread_id: str | None = Form(default=None),
        tts: bool = Form(default=True),
    ) -> dict[str, Any]:
        _check_rate_limit(request)
        audio_bytes = await audio.read()
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Audio file is empty.")
        try:
            transcript = await asyncio.to_thread(
                transcribe_audio, audio_bytes, audio.filename or "audio.webm"
            )
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Voice transcription failed.") from exc
        if not transcript:
            raise HTTPException(status_code=400, detail="Could not hear any speech. Please try again.")

        turn = await asyncio.to_thread(_run_chat_turn, transcript, thread_id)
        mp3_bytes = b""
        if tts:
            try:
                mp3_bytes = await asyncio.to_thread(synthesize_speech, turn["reply"])
            except Exception:
                mp3_bytes = b""
        return {
            **turn,
            "transcript": mask_pii(transcript),
            "audio_base64": base64.b64encode(mp3_bytes).decode("ascii"),
        }

    @api.get("/pending")
    def pending() -> dict[str, list[dict[str, Any]]]:
        return {"pending": list(pending_approvals.values())}

    @api.post("/approve")
    def approve(req: ApproveRequest) -> dict[str, Any]:
        if req.thread_id not in pending_approvals:
            raise HTTPException(status_code=400, detail="No pending approval for this thread.")

        agent = _get_agent()
        clean_reason = mask_pii(req.reason.strip()[:200])
        reason = clean_reason or (
            "approved by staff" if req.decision == "approve" else "rejected by staff"
        )
        log_event(
            log_file,
            "approval",
            level="INFO",
            thread_id=req.thread_id,
            tool="issue_refund",
            decision=req.decision,
            reason=reason,
        )

        decision_payload = (
            {"type": "approve"}
            if req.decision == "approve"
            else {"type": "reject", "message": reason}
        )
        cfg = {"configurable": {"thread_id": req.thread_id}}
        result = agent.invoke(Command(resume={"decisions": [decision_payload]}), config=cfg)

        next_pending = _extract_pending_approval(result)
        if next_pending is None:
            pending_approvals.pop(req.thread_id, None)

        return {
            "thread_id": req.thread_id,
            "reply": _extract_reply(result),
            "pending_approval": next_pending,
        }

    @api.post("/triage")
    def triage(req: TriageRequest, request: Request) -> dict[str, Any]:
        _check_rate_limit(request)
        err = check_input(req.message)
        if err == "empty":
            raise HTTPException(status_code=400, detail="Message cannot be empty.")
        if err == "too_long":
            raise HTTPException(status_code=400, detail="Message exceeds 1,000 characters.")
        result = triage_message(req.message, _get_model())
        return result.model_dump()

    @api.get("/orders/{order_id}")
    def get_order_endpoint(order_id: str) -> dict[str, Any]:
        order = _get_store().get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found.")
        return order

    @api.get("/products")
    def search_products_endpoint(q: str = "") -> dict[str, list[dict[str, Any]]]:
        return {"products": _get_store().find_products(q)}

    @api.post("/refund-check")
    def refund_check_endpoint(req: RefundCheckRequest) -> dict[str, Any]:
        return _get_store().check_refund(req.order_id, req.sku, req.reason)

    @api.get("/tickets")
    def list_tickets_endpoint() -> dict[str, list[dict[str, Any]]]:
        return {"tickets": _get_store().list_tickets()}

    @api.post("/tickets")
    def create_ticket_endpoint(req: TicketCreateRequest) -> dict[str, Any]:
        res = _get_store().create_ticket(
            summary=req.summary,
            category=req.category,
            priority=req.priority,
            order_id=req.order_id,
        )
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res.get("error", "Invalid ticket."))
        return res

    @api.get("/logs")
    def logs(last: int = 20) -> dict[str, Any]:
        summary = summarize_logs(log_file)
        recent: list[dict[str, Any]] = []
        if log_file.exists():
            lines = log_file.read_text(encoding="utf-8").splitlines()[-last:]
            for line in lines:
                try:
                    recent.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return {"summary": summary, "recent": recent}

    @api.get("/logs/export", response_class=PlainTextResponse)
    def export_logs_endpoint() -> PlainTextResponse:
        content = log_file.read_text(encoding="utf-8") if log_file.exists() else ""
        return PlainTextResponse(
            content=content,
            media_type="application/x-ndjson",
            headers={"Content-Disposition": 'attachment; filename="copilot-logs.jsonl"'},
        )

    return api


app = create_app()
