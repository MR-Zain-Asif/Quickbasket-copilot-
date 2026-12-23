"""FastAPI backend for QuickBasket Support Copilot using the same guardrails and logs as CLI."""

import difflib
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response, StreamingResponse
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command
from pydantic import BaseModel

from copilot.agent import (
    build_agent,
    get_cart_picker,
    init_cart_picker,
    reset_active_user_id,
    reset_cart_picker,
    set_active_user_id,
)
from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.knowledge import HelpSearch
from copilot.logs import log_event, summarize_logs
from copilot.safety import check_input, is_off_topic, mask_pii
from copilot.staff_agent import build_staff_agent
from copilot.store import Store
from copilot.supabase_db import SupabaseDB, SupabaseError
from copilot.tickets import TicketDesk, approve_refund_ticket, detect_handover, reject_refund_ticket
from copilot.triage import triage_message

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

PENDING_CUSTOMER_REPLY = (
    "Your refund request has been forwarded to our team. "
    "Our staff will review and process your refund shortly."
)


class ChatRequest(BaseModel):
    message: str
    thread_id: str | None = None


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


class RefundUserRequest(BaseModel):
    order_id: str
    reason: str
    sku: str = ""
    product_name: str = ""


class TicketCreateRequest(BaseModel):
    summary: str
    category: str
    priority: str
    order_id: str | None = None


class SignupRequest(BaseModel):
    email: str
    password: str
    full_name: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


class CartAddRequest(BaseModel):
    sku: str
    qty: int = 1


class CartUpdateRequest(BaseModel):
    sku: str
    qty: int


class CheckoutRequest(BaseModel):
    ship_name: str
    ship_phone: str
    ship_address: str
    payment_method: Literal["cod", "card"] = "cod"


class RoleUpdateRequest(BaseModel):
    role: Literal["customer", "staff", "admin"]


class OrderStatusRequest(BaseModel):
    status: Literal["placed", "packed", "out_for_delivery", "delivered", "cancelled"]


class RestockCreateRequest(BaseModel):
    items: list[dict[str, Any]]


class RestockOrderRequest(BaseModel):
    qty: int = 25


class CreateStaffRequest(BaseModel):
    full_name: str
    email: str
    password: str


class CreateProductRequest(BaseModel):
    sku: str
    name: str
    category: str = "grocery"
    price: int
    stock: int = 25
    is_fresh: bool = False


class RefundDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    reason: str = ""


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
    db: Any | None = None,
    search: HelpSearch | None = None,
    desk: TicketDesk | None = None,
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
        "staff_agent": None,
        "model": model,
        "store": store,
        "db": db,
        "search": search,
        "desk": desk,
        "desk_default_mem": store is not None and desk is None,
        "seeded": False,
    }
    pending_approvals: dict[str, dict[str, Any]] = {}
    rate_buckets: dict[str, list[float]] = {}

    def _get_store() -> Store:
        if state["store"] is None:
            db_path = os.getenv("DB_PATH", "db/quickbasket.db").strip() or "db/quickbasket.db"
            state["store"] = Store(db_path=db_path)
        return state["store"]

    def _get_desk() -> TicketDesk:
        if state["desk"] is None:
            if state["desk_default_mem"]:
                state["desk"] = TicketDesk(":memory:")
            else:
                db_path = os.getenv("DB_PATH", "db/quickbasket.db").strip() or "db/quickbasket.db"
                state["desk"] = TicketDesk(db_path=db_path)
        return state["desk"]

    def _get_db() -> Any | None:
        if state["db"] is None:
            candidate = SupabaseDB()
            if candidate.is_configured:
                state["db"] = candidate
        if state["db"] is not None and not state["seeded"]:
            state["seeded"] = True
            try:
                state["db"].seed_products_if_empty()
            except Exception:
                pass
        return state["db"]

    def _get_model() -> BaseChatModel:
        if state["model"] is None:
            state["model"] = get_model()
        return state["model"]

    def _get_search() -> Any:
        if state["search"] is None:
            collection = os.getenv("WEAVIATE_COLLECTION", "QuickBasketHelp").strip() or "QuickBasketHelp"
            min_score = float(os.getenv("MIN_SCORE", "0.6").strip() or "0.6")
            embeddings = get_embeddings()

            class _LazyHelpSearch:
                def __init__(self) -> None:
                    self._inner: HelpSearch | None = None

                def search(self, query: str) -> dict[str, Any]:
                    if self._inner is None:
                        self._inner = HelpSearch(
                            client=get_vector_client(),
                            embeddings=embeddings,
                            collection=collection,
                            min_score=min_score,
                        )
                    return self._inner.search(query)

            state["search"] = _LazyHelpSearch()
        return state["search"]

    def _record_admin_refund_ticket(info: dict[str, Any]) -> None:
        rows = _load_refunds()
        tid = info.get("ticket_id", "")
        if any(r.get("ticket_id") == tid for r in rows):
            return
        rows.insert(
            0,
            {
                "id": tid or f"RF-{len(rows) + 1:04d}",
                "ticket_id": tid,
                "order_id": info.get("order_id", ""),
                "customer_name": info.get("customer_name", "Customer"),
                "item_name": info.get("sku", "Item"),
                "sku": info.get("sku", ""),
                "qty": 1,
                "amount": int(info.get("amount", 0)),
                "reason": info.get("reason", "damaged"),
                "status": "pending_ceo",
                "order_date": info.get("order_date", "-"),
                "delivered_at": info.get("delivered_at", "-"),
            },
        )
        _save_refunds(rows)

    def _get_agent() -> Any:
        if state["agent"] is None:
            active_search = state["search"]
            if active_search is None:
                try:
                    active_search = _get_search()
                except Exception:
                    active_search = None
            state["agent"] = build_agent(
                model=_get_model(),
                store=_get_store(),
                log_path=log_file,
                db=_get_db(),
                search=active_search,
                desk=_get_desk(),
                on_refund_ticket=_record_admin_refund_ticket,
            )
        return state["agent"]

    def _get_staff_agent() -> Any:
        if state["staff_agent"] is None:
            state["staff_agent"] = build_staff_agent(
                model=_get_model(),
                db=_get_db(),
                load_restocks=_load_restocks,
                save_restocks=_save_restocks,
                log_path=log_file,
            )
        return state["staff_agent"]

    def _extract_bearer(request: Request) -> str:
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        return ""

    def _require_user(request: Request) -> dict[str, Any]:
        active_db = _get_db()
        if active_db is None:
            raise HTTPException(status_code=503, detail="Supabase is not configured.")
        token = _extract_bearer(request)
        if not token:
            raise HTTPException(status_code=401, detail="Authentication required.")
        try:
            return active_db.get_user(token)
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    def _optional_user(request: Request) -> dict[str, Any] | None:
        active_db = _get_db()
        token = _extract_bearer(request)
        if active_db is None or not token:
            return None
        try:
            return active_db.get_user(token)
        except SupabaseError:
            return None

    def _require_staff(request: Request) -> dict[str, Any]:
        user = _require_user(request)
        if user.get("role") not in {"staff", "admin"}:
            raise HTTPException(status_code=403, detail="Staff access required.")
        return user

    def _require_admin(request: Request) -> dict[str, Any]:
        user = _require_user(request)
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Admin (CEO) access required.")
        return user

    restock_file = log_file.parent / "restock_requests.json"
    refund_file = log_file.parent / "refund_requests.json"

    def _load_restocks() -> list[dict[str, Any]]:
        active_db = _get_db()
        if active_db is not None and hasattr(active_db, "load_portal_records") and getattr(active_db, "secret_key", ""):
            try:
                return active_db.load_portal_records("RESTOCK")
            except Exception:
                pass
        if not restock_file.exists():
            return []
        try:
            return json.loads(restock_file.read_text(encoding="utf-8"))
        except Exception:
            return []

    def _save_restocks(rows: list[dict[str, Any]]) -> None:
        active_db = _get_db()
        if active_db is not None and hasattr(active_db, "save_portal_records") and getattr(active_db, "secret_key", ""):
            try:
                active_db.save_portal_records("RESTOCK", rows)
                return
            except Exception:
                pass
        restock_file.parent.mkdir(parents=True, exist_ok=True)
        restock_file.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    def _load_refunds() -> list[dict[str, Any]]:
        active_db = _get_db()
        if active_db is not None and hasattr(active_db, "load_portal_records") and getattr(active_db, "secret_key", ""):
            try:
                return active_db.load_portal_records("REFUND")
            except Exception:
                pass
        if not refund_file.exists():
            return []
        try:
            return json.loads(refund_file.read_text(encoding="utf-8"))
        except Exception:
            return []

    def _save_refunds(rows: list[dict[str, Any]]) -> None:
        active_db = _get_db()
        if active_db is not None and hasattr(active_db, "save_portal_records") and getattr(active_db, "secret_key", ""):
            try:
                active_db.save_portal_records("REFUND", rows)
                return
            except Exception:
                pass
        refund_file.parent.mkdir(parents=True, exist_ok=True)
        refund_file.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    def _check_supabase_order_refund(sb_order: dict[str, Any], sku: str, reason: str) -> dict[str, Any]:
        from datetime import date, datetime, timezone
        from copilot.store import _normalize_reason

        if str(sb_order.get("status", "")).lower() != "delivered":
            return {"eligible": False, "amount": 0, "message": "Only delivered orders can get a refund."}
        norm_reason = _normalize_reason(reason)
        valid_reasons = {"damaged", "wrong_item", "missing", "expired", "not_working", "changed_mind"}
        if norm_reason not in valid_reasons:
            return {"eligible": False, "amount": 0, "message": f"Invalid refund reason '{reason}'."}

        line = next(
            (it for it in sb_order.get("items", []) if str(it.get("sku", "")).upper() == sku.strip().upper()),
            None,
        )
        if not line:
            return {"eligible": False, "amount": 0, "message": f"Item {sku} not found in order {sb_order.get('id')}."}

        prod = _get_db().get_product(sku)
        cat = str((prod or {}).get("category", "grocery")).lower()
        is_fresh = bool((prod or {}).get("is_fresh", False)) or cat == "fresh"

        if is_fresh and norm_reason in {"changed_mind", "not_working"}:
            return {"eligible": False, "amount": 0, "message": "Fresh items cannot be refunded for changed mind or not working."}
        if cat == "electronics" and norm_reason == "changed_mind":
            return {"eligible": False, "amount": 0, "message": "Electronics cannot be refunded for changed mind."}

        deliv_raw = str(sb_order.get("delivered_at") or sb_order.get("created_at") or "")
        days_since = 0
        if deliv_raw:
            try:
                deliv_date = date.fromisoformat(deliv_raw[:10])
                today_date = datetime.now(timezone.utc).date()
                days_since = max(0, (today_date - deliv_date).days)
            except ValueError:
                days_since = 0
        max_days = 1 if is_fresh else 7
        if days_since > max_days:
            return {"eligible": False, "amount": 0, "message": f"Refund window expired ({days_since} days since delivery; max {max_days} days)."}

        amount = int(line.get("unit_price", 0)) * int(line.get("qty", 1))
        return {
            "eligible": True,
            "amount": amount,
            "message": f"Eligible for Rs {amount} refund ({line.get('name', sku)}).",
            "item_name": line.get("name", sku),
            "qty": int(line.get("qty", 1)),
        }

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
    @api.get("/customer", response_class=HTMLResponse)
    @api.get("/staff", response_class=HTMLResponse)
    @api.get("/admin", response_class=HTMLResponse)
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

    @api.get("/images/{filename}")
    def image_asset(filename: str) -> Response:
        if not filename.endswith((".jpg", ".jpeg", ".png", ".webp")) or "/" in filename or "\\" in filename or ".." in filename:
            raise HTTPException(status_code=404, detail="Image not found.")
        asset_path = FRONTEND_DIR / "images" / filename
        if not asset_path.exists():
            raise HTTPException(status_code=404, detail="Image not found.")
        media = "image/png" if filename.endswith(".png") else ("image/webp" if filename.endswith(".webp") else "image/jpeg")
        return Response(content=asset_path.read_bytes(), media_type=media)

    @api.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    def _try_fast_user_action(msg: str, user: dict[str, Any] | None, active_db: Any | None) -> dict[str, Any] | None:
        if user is None or active_db is None or state["model"] is not None and type(state["model"]).__name__ == "FakeChatModel":
            return None
        if check_input(msg) is not None or is_off_topic(msg):
            return None
        low = " ".join(msg.lower().split())
        uid = user["id"]

        if re.fullmatch(r"(?:hi|hello|hey|salam|assalam[- ]?o[- ]?alaikum|aoa|good\s+(?:morning|afternoon|evening)|thanks|thank\s+you|shukriya|bye|ok|okay)[!.?]*", low):
            if any(w in low for w in ("thank", "shukriya")):
                reply = "You're welcome! Let me know if you need anything else from QuickBasket."
            elif "bye" in low:
                reply = "Goodbye! Have a great day with QuickBasket."
            elif any(w in low for w in ("salam", "aoa")):
                reply = "Wa-alaikum-assalam! Welcome to QuickBasket. How can I help you with your groceries, cart, orders, or refunds today?"
            else:
                reply = "Hello! Welcome to QuickBasket. How can I help you with your groceries, cart, orders, or refunds today?"
            return {"reply": reply, "tool_steps": [], "cart_picker": [], "cart_updated": False, "order_placed": False}

        if re.search(r"\b(?:view|show|check|see)\s+(?:my\s+)?cart\b|\bmera\s+cart\b", low):
            cart = active_db.get_cart(uid)
            if not cart["items"]:
                reply = "Your cart is currently empty."
            else:
                lines = [f"- {it['name']} x{it['qty']} — Rs {it['line_total']:,}" for it in cart["items"]]
                reply = (
                    "Here is your cart:\n"
                    + "\n".join(lines)
                    + f"\n\nSubtotal: Rs {cart['subtotal']:,} | Delivery Fee: Rs {cart['delivery_fee']:,} | **Total: Rs {cart['total']:,}**"
                )
            return {"reply": reply, "tool_steps": ["using view_cart"], "cart_picker": [], "cart_updated": False, "order_placed": False}

        if re.search(r"\b(?:add|put|cart|order|buy|mangwa|daal|dal|karo)\b", low) and re.search(r"\b\d+\b", low) and not re.search(r"\b(?:refund|return|cancel|track|status|remove|delete)\b", low):
            cleaned = re.sub(r"\b(?:to\s+my\s+cart|to\s+cart|in\s+cart|into\s+cart|please|pls|all\s+of\s+this|add\s+to\s+cart|make\s+my\s+order|add|put|buy|order|karo|aur|and|mere|cart\s+mein)\b", ",", low)
            pairs = re.findall(r"(\d+)\s+([a-z][a-z0-9\s]{1,35}?)(?=,|$|\band\b|\d)", cleaned)
            if pairs:
                added_lines: list[str] = []
                errors: list[str] = []
                last_cart: dict[str, Any] | None = None
                for qty_s, raw_name in pairs:
                    name_q = raw_name.strip(" .,-")
                    if not name_q:
                        continue
                    qty = int(qty_s)
                    matches = active_db.list_products(query=name_q)
                    if not matches:
                        errors.append(f"'{name_q}' not found")
                        continue
                    prod = matches[0]
                    try:
                        last_cart = active_db.add_to_cart(uid, prod["sku"], qty)
                        added_lines.append(f"- {prod['name']} x{qty} (Rs {int(prod['price']) * qty:,})")
                    except Exception as exc:
                        errors.append(f"{prod['name']}: {exc}")
                if added_lines or errors:
                    parts = []
                    if added_lines:
                        parts.append("Added to your cart:\n" + "\n".join(added_lines))
                    if errors:
                        parts.append("Could not add: " + "; ".join(errors))
                    if last_cart:
                        parts.append(f"\nSubtotal: Rs {last_cart['subtotal']:,} | Delivery Fee: Rs {last_cart['delivery_fee']:,} | **Total: Rs {last_cart['total']:,}**")
                    return {
                        "reply": "\n".join(parts),
                        "tool_steps": ["using add_multiple_to_cart"],
                        "cart_picker": [],
                        "cart_updated": bool(added_lines),
                        "order_placed": False,
                    }

        is_non_shop = bool(re.search(r"\b(?:refund|return|cancel|track|status|where\s+is|remove|delete|help|policy|hours|delivery|hello|hi|salam)\b", low))
        picker_match = re.match(
            r"^(?:i\s+want\s+to\s+(?:order|buy)|want\s+to\s+(?:order|buy)|need\s+(?:to\s+)?(?:order|buy)|make\s+my\s+order|place\s+my\s+order|order|buy|add|get\s+me|give\s+me|i\s+need)(?:\s+(.*))?$",
            low,
        )
        urdu_aliases = {
            "chaye": "tea", "chai": "tea", "doodh": "milk", "chawal": "basmati rice",
            "cheeni": "sugar", "anda": "eggs", "anday": "eggs", "kela": "bananas",
            "kelay": "bananas", "tamatar": "tomatoes", "dahi": "yogurt", "tel": "oil",
            "biskut": "biscuits", "sabun": "washing powder", "surf": "washing powder",
            "istri": "steam iron", "ketli": "electric kettle", "juicer": "blender",
            "bulb": "led bulbs",
        }
        if not is_non_shop and not re.search(r"\b\d+\b", low) and (picker_match or any(w in low for w in urdu_aliases) or len(low.split()) <= 8):
            raw_clean = picker_match.group(1) if picker_match and picker_match.group(1) is not None else low
            if picker_match and picker_match.group(1) is None:
                raw_clean = ""
            cleaned = re.sub(
                r"\b(?:mujhe|mujh|chahiye|chaiye|mangwa|mangwana|dena|karo|karna\s+hai|to\s+my\s+cart|to\s+cart|in\s+cart|into\s+cart|please|pls|my|the|some|want|need|order|buy|add|get\s+me|give\s+me)\b",
                " ",
                raw_clean,
            ).strip()
            for alias, target in urdu_aliases.items():
                cleaned = re.sub(rf"\b{alias}\b", target, cleaned)
            parts = [p.strip() for p in re.split(r",|\band\b|\baur\b", cleaned) if p.strip()]
            picker: list[dict[str, Any]] = []
            seen: set[str] = set()
            not_found: list[str] = []
            all_prods = active_db.list_products()
            if picker_match and not parts:
                for m in all_prods:
                    if int(m.get("stock", 0)) > 0 and len(picker) < 8:
                        picker.append({
                            "sku": m["sku"],
                            "name": m["name"],
                            "price": int(m["price"]),
                            "stock": int(m["stock"]),
                            "category": m.get("category", "grocery"),
                            "is_fresh": bool(m.get("is_fresh", False)),
                            "suggested_qty": 0,
                        })
            else:
                def _add_match(prod: dict[str, Any]) -> None:
                    if prod["sku"] not in seen:
                        if int(prod.get("stock", 0)) > 0:
                            seen.add(prod["sku"])
                            picker.append({
                                "sku": prod["sku"],
                                "name": prod["name"],
                                "price": int(prod["price"]),
                                "stock": int(prod["stock"]),
                                "category": prod.get("category", "grocery"),
                                "is_fresh": bool(prod.get("is_fresh", False)),
                                "suggested_qty": 1,
                            })
                        elif prod["name"] not in not_found:
                            not_found.append(f"{prod['name']} (out of stock)")

                all_prods_cache: list[dict[str, Any]] | None = None

                def _fuzzy_match(term: str) -> list[dict[str, Any]]:
                    nonlocal all_prods_cache
                    if all_prods_cache is None:
                        all_prods_cache = active_db.list_products()
                    word_map: dict[str, list[dict[str, Any]]] = {}
                    for p in all_prods_cache:
                        for w in re.findall(r"[a-z0-9]+", str(p.get("name", "")).lower()):
                            if len(w) >= 3:
                                word_map.setdefault(w, []).append(p)
                    close = difflib.get_close_matches(term.lower(), list(word_map.keys()), n=1, cutoff=0.6)
                    return word_map[close[0]] if close else []

                for part in parts:
                    matches = active_db.list_products(query=part)
                    if not matches and " " not in part:
                        matches = _fuzzy_match(part)
                    if matches:
                        for m in matches[:3]:
                            _add_match(m)
                    else:
                        # Handle space-separated items like "rice blender steam iron power bank"
                        words = part.split()
                        matched_any = False
                        i = 0
                        while i < len(words):
                            found_here = False
                            if i + 1 < len(words):
                                two = f"{words[i]} {words[i + 1]}"
                                m2 = active_db.list_products(query=two)
                                if m2:
                                    for m in m2[:2]:
                                        _add_match(m)
                                    i += 2
                                    found_here = True
                                    matched_any = True
                            if not found_here:
                                m1 = active_db.list_products(query=words[i])
                                if not m1 and len(words[i]) >= 3:
                                    m1 = _fuzzy_match(words[i])
                                if m1:
                                    for m in m1[:2]:
                                        _add_match(m)
                                    matched_any = True
                                else:
                                    not_found.append(words[i])
                                i += 1
                        if not matched_any and part not in not_found:
                            not_found.append(part)
            if picker or (not_found and picker_match):
                msg_parts = []
                if picker:
                    msg_parts.append("Please select your quantities in the pop-up and click **OK — Add to Cart**.")
                if not_found:
                    msg_parts.append(f"Currently unavailable: {', '.join(not_found)}.")
                return {
                    "reply": " ".join(msg_parts),
                    "tool_steps": ["using propose_cart_items"],
                    "cart_picker": picker,
                    "cart_updated": False,
                    "order_placed": False,
                }

        if not re.search(r"\bqb[-\s]?[a-z0-9]{4,8}\b", low) and re.search(r"\b(?:track\s+my\s+orders?|show\s+my\s+orders?|mere\s+orders?)\b|(?<!make\s)(?<!place\s)(?<!create\s)\bmy\s+orders?\b", low):
            orders = active_db.list_user_orders(uid)
            if not orders:
                reply = "You have not placed any orders yet."
            else:
                lines = [f"- **{o['id']}** ({o['status']}) — Rs {int(o['total']):,}" for o in orders[:5]]
                reply = "Your recent orders:\n" + "\n".join(lines)
            return {"reply": reply, "tool_steps": ["using my_orders"], "cart_picker": [], "cart_updated": False, "order_placed": False}
        return None

    def _maybe_handover(message: str, user: dict[str, Any] | None) -> dict[str, Any] | None:
        reason = detect_handover(message)
        if reason is None:
            return None
        cid = user["id"] if user else "storefront"
        res = _get_desk().create(
            customer_id=cid,
            reason=reason,
            summary=message[:200],
            chat_summary=message[:500],
        )
        if res.get("ok"):
            log_event(log_file, "escalated", level="INFO", reason=reason, ticket_id=res["ticket_id"])
            return {"ticket_id": res["ticket_id"], "status": res["status"]}
        return None

    @api.post("/chat")
    def chat(req: ChatRequest, request: Request) -> dict[str, Any]:
        _check_rate_limit(request)
        thread_id = req.thread_id or uuid.uuid4().hex[:8]
        user = _optional_user(request)
        _maybe_handover(req.message, user)
        fast = _try_fast_user_action(req.message, user, _get_db())
        if fast is not None:
            return {"thread_id": thread_id, "pending_approval": None, **fast}
        agent = _get_agent()
        cfg = {"configurable": {"thread_id": thread_id}}
        tok = set_active_user_id(user["id"] if user else None)
        ptok = init_cart_picker()
        try:
            result = agent.invoke({"messages": [{"role": "user", "content": req.message}]}, config=cfg)
            cart_picker = get_cart_picker()
        except Exception as exc:
            log_event(
                log_file,
                "error",
                level="ERROR",
                thread_id=thread_id,
                where="api:chat",
                error=str(exc),
            )
            raise HTTPException(
                status_code=503,
                detail="The support service is temporarily busy. Please try again in a moment.",
            ) from exc
        finally:
            reset_cart_picker(ptok)
            reset_active_user_id(tok)
        tool_steps = _extract_tool_steps(result)
        cart_updated = any(
            s in " ".join(tool_steps)
            for s in ("add_to_cart", "add_multiple_to_cart", "remove_from_cart", "place_order")
        )
        order_placed = any("place_order" in s for s in tool_steps)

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
            pending_approvals[thread_id] = {
                "thread_id": thread_id,
                "tool": pending.get("tool", "issue_refund"),
                "order_id": order_id,
                "sku": sku,
                "item_name": item_name,
                "amount": int(chk.get("amount", 0)),
                "reason": reason,
                "args": args,
            }
            return {
                "thread_id": thread_id,
                "reply": PENDING_CUSTOMER_REPLY,
                "tool_steps": tool_steps,
                "pending_approval": pending,
            }

        pending_approvals.pop(thread_id, None)
        return {
            "thread_id": thread_id,
            "reply": _extract_reply(result),
            "tool_steps": tool_steps,
            "pending_approval": None,
            "cart_picker": cart_picker,
            "cart_updated": cart_updated,
            "order_placed": order_placed,
        }

    @api.post("/chat/stream")
    def chat_stream(req: ChatRequest, request: Request) -> StreamingResponse:
        _check_rate_limit(request)
        thread_id = req.thread_id or uuid.uuid4().hex[:8]
        user = _optional_user(request)
        fast = _try_fast_user_action(req.message, user, _get_db())

        stream_headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        if fast is not None or (state["model"] is not None and type(state["model"]).__name__ == "FakeChatModel"):
            res = {"thread_id": thread_id, "pending_approval": None, **fast} if fast is not None else chat(req, request)

            def _fast_gen() -> Any:
                reply = str(res.get("reply") or "")
                words = reply.split(" ")
                for i in range(0, len(words), 2):
                    chunk = " ".join(words[i : i + 2]) + (" " if i + 2 < len(words) else "")
                    yield f"data: {json.dumps({'type': 'chunk', 'text': chunk})}\n\n"
                    time.sleep(0.015)
                yield f"data: {json.dumps({'type': 'done', 'payload': res})}\n\n"

            return StreamingResponse(_fast_gen(), media_type="text/event-stream", headers=stream_headers)

        def _stream_gen() -> Any:
            _maybe_handover(req.message, user)
            agent = _get_agent()
            cfg = {"configurable": {"thread_id": thread_id}}
            tok = set_active_user_id(user["id"] if user else None)
            ptok = init_cart_picker()
            full_reply = ""
            tool_steps: list[str] = []
            try:
                for chunk, meta in agent.stream(
                    {"messages": [{"role": "user", "content": req.message}]},
                    config=cfg,
                    stream_mode="messages",
                ):
                    if isinstance(chunk, AIMessage):
                        if chunk.tool_calls:
                            for tc in chunk.tool_calls:
                                if tc.get("name"):
                                    tool_steps.append(f"using {tc['name']}")
                        if chunk.content and not chunk.tool_calls:
                            piece = mask_pii(str(chunk.content))
                            if "qb-secret" in (full_reply + piece).lower():
                                continue
                            full_reply += piece
                            yield f"data: {json.dumps({'type': 'chunk', 'text': piece})}\n\n"
                cart_picker = get_cart_picker()
            except Exception as exc:
                log_event(log_file, "error", level="ERROR", thread_id=thread_id, where="api:chat_stream", error=str(exc))
                err_msg = "The support service is temporarily busy. Please try again in a moment."
                yield f"data: {json.dumps({'type': 'chunk', 'text': err_msg})}\n\n"
                yield f"data: {json.dumps({'type': 'done', 'payload': {'thread_id': thread_id, 'reply': err_msg}})}\n\n"
                return
            finally:
                reset_cart_picker(ptok)
                reset_active_user_id(tok)

            cart_updated = any(
                s in " ".join(tool_steps)
                for s in ("add_to_cart", "add_multiple_to_cart", "remove_from_cart", "place_order")
            )
            order_placed = any("place_order" in s for s in tool_steps)
            payload = {
                "thread_id": thread_id,
                "reply": full_reply,
                "tool_steps": tool_steps,
                "pending_approval": None,
                "cart_picker": cart_picker,
                "cart_updated": cart_updated,
                "order_placed": order_placed,
            }
            yield f"data: {json.dumps({'type': 'done', 'payload': payload})}\n\n"

        return StreamingResponse(_stream_gen(), media_type="text/event-stream", headers=stream_headers)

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
        desk_tickets = _get_desk().open_tickets()
        store_tickets = _get_store().list_tickets()
        seen = {t["ticket_id"] for t in desk_tickets}
        merged = list(desk_tickets) + [t for t in store_tickets if t["ticket_id"] not in seen]
        return {"tickets": merged}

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
        _get_desk().create(
            customer_id="storefront",
            reason="not_found",
            summary=req.summary,
            category=req.category,
            priority=req.priority,
            order_id=req.order_id,
        )
        return res

    @api.get("/staff/desk/tickets")
    def staff_desk_list_tickets(request: Request) -> dict[str, Any]:
        _require_staff(request)
        return {"tickets": _get_desk().open_tickets()}

    @api.post("/staff/desk/tickets/{ticket_id}/approve")
    def staff_desk_approve_ticket(ticket_id: str, request: Request) -> dict[str, Any]:
        _require_staff(request)
        res = approve_refund_ticket(_get_desk(), _get_store(), ticket_id)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res.get("error", "Could not approve."))
        log_event(log_file, "refund_paid", level="INFO", refund_id=res["refund_id"], amount=res["amount"])
        return res

    class StaffDeskTextRequest(BaseModel):
        reason: str = ""

    @api.post("/staff/desk/tickets/{ticket_id}/reject")
    def staff_desk_reject_ticket(ticket_id: str, req: StaffDeskTextRequest, request: Request) -> dict[str, Any]:
        _require_staff(request)
        res = reject_refund_ticket(_get_desk(), ticket_id, req.reason or "Declined by staff")
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res.get("error", "Could not reject."))
        return res

    @api.post("/staff/desk/tickets/{ticket_id}/reply")
    def staff_desk_reply_ticket(ticket_id: str, req: StaffDeskTextRequest, request: Request) -> dict[str, Any]:
        _require_staff(request)
        res = _get_desk().reply(ticket_id, req.reason)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res.get("error", "Could not reply."))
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

    # ── Auth & Storefront Endpoints ──────────────────────────────────

    @api.post("/auth/signup")
    def auth_signup(req: SignupRequest) -> dict[str, Any]:
        active_db = _get_db()
        if active_db is None:
            raise HTTPException(status_code=503, detail="Supabase is not configured.")
        try:
            return active_db.signup(req.email, req.password, req.full_name)
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.post("/auth/login")
    def auth_login(req: LoginRequest) -> dict[str, Any]:
        active_db = _get_db()
        if active_db is None:
            raise HTTPException(status_code=503, detail="Supabase is not configured.")
        try:
            return active_db.login(req.email, req.password)
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.post("/auth/refresh")
    def auth_refresh(req: dict[str, str]) -> dict[str, Any]:
        active_db = _get_db()
        if active_db is None:
            raise HTTPException(status_code=503, detail="Supabase is not configured.")
        try:
            return active_db.refresh_session(req.get("refresh_token", ""))
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.get("/auth/me")
    def auth_me(request: Request) -> dict[str, Any]:
        return {"user": _require_user(request)}

    @api.get("/store/products")
    def store_products(q: str = "", category: str = "") -> dict[str, list[dict[str, Any]]]:
        active_db = _get_db()
        if active_db is not None:
            try:
                return {"products": active_db.list_products(query=q, category=category)}
            except SupabaseError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        return {"products": _get_store().find_products(q)}

    @api.get("/cart")
    def get_cart_endpoint(request: Request) -> dict[str, Any]:
        user = _require_user(request)
        try:
            return _get_db().get_cart(user["id"])
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.post("/cart/add")
    def add_cart_endpoint(req: CartAddRequest, request: Request) -> dict[str, Any]:
        user = _require_user(request)
        try:
            return _get_db().add_to_cart(user["id"], req.sku, req.qty)
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.patch("/cart/item")
    def update_cart_endpoint(req: CartUpdateRequest, request: Request) -> dict[str, Any]:
        user = _require_user(request)
        try:
            return _get_db().update_cart_qty(user["id"], req.sku, req.qty)
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.delete("/cart/item/{sku}")
    def delete_cart_endpoint(sku: str, request: Request) -> dict[str, Any]:
        user = _require_user(request)
        try:
            return _get_db().remove_from_cart(user["id"], sku)
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.post("/checkout")
    def checkout_endpoint(req: CheckoutRequest, request: Request) -> dict[str, Any]:
        user = _require_user(request)
        try:
            order = _get_db().checkout(
                user["id"],
                req.ship_name,
                req.ship_phone,
                req.ship_address,
                req.payment_method,
            )
            log_event(
                log_file,
                "order_placed",
                level="INFO",
                order_id=order.get("order_id"),
                total=order.get("total"),
            )
            return order
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.get("/my-orders")
    def my_orders_endpoint(request: Request) -> dict[str, list[dict[str, Any]]]:
        user = _require_user(request)
        try:
            return {"orders": _get_db().list_user_orders(user["id"])}
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.get("/my-orders/{order_id}")
    def my_order_detail_endpoint(order_id: str, request: Request) -> dict[str, Any]:
        user = _require_user(request)
        try:
            order = _get_db().get_user_order(user["id"], order_id)
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        if order is None:
            order = _get_store().get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found.")
        return order

    @api.post("/refund-request")
    def refund_request_endpoint(req: RefundUserRequest, request: Request) -> dict[str, Any]:
        user = _require_user(request)
        resolved_sku = req.sku.strip()
        if not resolved_sku and req.product_name.strip():
            pname = req.product_name.strip().lower()
            order = _get_store().get_order(req.order_id) or _get_db().get_user_order(user["id"], req.order_id)
            if order:
                for line in order.get("items", []):
                    if pname in str(line.get("name", "")).lower() or pname == str(line.get("sku", "")).lower():
                        resolved_sku = str(line.get("sku", ""))
                        break
            if not resolved_sku:
                matches = _get_store().find_products(req.product_name.strip()) or _get_db().list_products(query=req.product_name.strip())
                if matches:
                    resolved_sku = str(matches[0].get("sku", ""))
        if not resolved_sku:
            return {
                "ok": False,
                "eligible": False,
                "amount": 0,
                "message": f"Product '{req.product_name or req.sku}' not found.",
            }

        sb_order = _get_db().get_user_order(user["id"], req.order_id) if _get_db() is not None else None
        legacy_order = _get_store().get_order(req.order_id)

        if legacy_order is not None:
            chk = _get_store().check_refund(req.order_id, resolved_sku, req.reason)
            order_meta = legacy_order
        elif sb_order is not None:
            chk = _check_supabase_order_refund(sb_order, resolved_sku, req.reason)
            order_meta = sb_order
        else:
            return {"ok": False, "eligible": False, "amount": 0, "message": f"Order {req.order_id} not found."}

        if not chk.get("eligible"):
            return {"ok": False, **chk}

        ticket = _get_store().create_ticket(
            summary=f"Refund request: {req.order_id} / {resolved_sku} ({req.reason}) - Rs {chk['amount']}",
            category="refund",
            priority="normal",
            order_id=req.order_id,
        )
        # Save detailed refund request for CEO Admin Panel review
        item_name = chk.get("item_name") or req.product_name or resolved_sku
        qty = chk.get("qty", 1)
        for line in order_meta.get("items", []):
            if str(line.get("sku", "")).upper() == resolved_sku.upper():
                item_name = line.get("name", item_name)
                qty = line.get("qty", qty)
                break
        refunds = _load_refunds()
        ref_entry = {
            "id": f"REF-{uuid.uuid4().hex[:6].upper()}",
            "ticket_id": ticket.get("ticket_id"),
            "user_id": user["id"],
            "order_id": order_meta.get("order_id") or order_meta.get("id") or req.order_id,
            "customer_name": order_meta.get("ship_name") or order_meta.get("customer_name") or user.get("full_name") or user.get("email"),
            "order_date": str(order_meta.get("created_at") or order_meta.get("placed_on") or "")[:10],
            "delivered_at": str(order_meta.get("delivered_at") or order_meta.get("delivered_on") or "")[:10],
            "sku": resolved_sku,
            "item_name": item_name,
            "qty": qty,
            "amount": int(chk["amount"]),
            "reason": req.reason,
            "status": "pending_ceo",
        }
        refunds.insert(0, ref_entry)
        _save_refunds(refunds)
        log_event(
            log_file,
            "refund_request",
            level="INFO",
            order_id=req.order_id,
            sku=resolved_sku,
            amount=chk["amount"],
            ticket_id=ticket.get("ticket_id"),
        )
        return {"ok": True, **chk, "ticket_id": ticket.get("ticket_id"), "refund_id": ref_entry["id"]}

    @api.get("/my-refunds")
    def my_refunds_endpoint(request: Request) -> dict[str, list[dict[str, Any]]]:
        user = _require_user(request)
        rows = [r for r in _load_refunds() if r.get("user_id") == user["id"]]
        return {"refunds": rows}

    def _try_fast_staff_action(msg: str, active_db: Any | None) -> dict[str, Any] | None:
        if active_db is None or (state["model"] is not None and type(state["model"]).__name__ == "FakeChatModel"):
            return None
        if check_input(msg) is not None or is_off_topic(msg):
            return None
        low = " ".join(msg.lower().split())

        if re.fullmatch(r"(?:hi|hello|hey|salam|assalam[- ]?o[- ]?alaikum|aoa|thanks|thank\s+you|shukriya|bye|ok|okay)[!.?]*", low):
            return {
                "reply": "Staff Copilot ready! Ask me to check out-of-stock items, list active orders, mark an order status, or request a restock (e.g. 'blender, 120').",
                "tool_steps": [],
                "updated": False,
            }

        if any(k in low for k in ("out of stock", "low stock", "check inventory", "stock check")):
            prods = active_db.list_products()
            oos = [p["name"] for p in prods if int(p.get("stock", 0)) <= 0]
            low_s = [f"{p['name']} ({p['stock']} left)" for p in prods if 0 < int(p.get("stock", 0)) <= 5]
            return {
                "reply": "**Out of stock:** " + (", ".join(oos) if oos else "None") + "\n**Low stock (<=5):** " + (", ".join(low_s) if low_s else "None"),
                "tool_steps": ["using check_inventory"],
                "updated": False,
            }

        if any(k in low for k in ("active order", "pending order", "show order", "orders to pack", "all order")):
            orders = active_db.list_all_orders()
            active = [o for o in orders if o.get("status") not in {"delivered", "cancelled"}]
            if not active:
                return {"reply": "All customer orders are delivered or cancelled!", "tool_steps": ["using list_active_orders"], "updated": False}
            lines = [f"- **{o['id']}** ({o['status']}) — {o.get('ship_name', '')} — Rs {int(o.get('total', 0)):,}" for o in active[:12]]
            return {"reply": "Active orders:\n" + "\n".join(lines), "tool_steps": ["using list_active_orders"], "updated": False}

        m_ord = re.search(r"\b(QB-?[A-Z0-9]+)\b", msg, re.IGNORECASE)
        if m_ord:
            oid = m_ord.group(1).upper()
            new_status = "delivered" if "deliver" in low else ("out_for_delivery" if ("out for delivery" in low or "dispatch" in low) else ("packed" if "pack" in low else None))
            if new_status:
                try:
                    updated = active_db.update_order_status(oid, new_status)
                    log_event(log_file, "staff_copilot_order_update", level="INFO", order_id=oid, status=new_status)
                    return {"reply": f"Order **{updated['order_id']}** marked as **{new_status}**.", "tool_steps": ["using update_order_status"], "updated": True}
                except SupabaseError as exc:
                    return {"reply": f"Could not update {oid}: {exc.message}", "tool_steps": [], "updated": False}

        if "refill" in low:
            rows = _load_restocks()
            target = next((r for r in rows if r.get("status") == "ordered_arrived"), None)
            if not target:
                return {"reply": "No arrived restock shipment found ready to refill.", "tool_steps": ["using refill_arrived_stock"], "updated": False}
            qty = int(target.get("ordered_qty", 25)) or 25
            names = []
            for it in target.get("items", []):
                active_db.refill_product_stock(it["sku"], qty)
                names.append(it["name"])
            target["status"] = "refilled"
            _save_restocks(rows)
            return {"reply": f"Refilled **{', '.join(names)}** (+{qty} units each) into store stock!", "tool_steps": ["using refill_arrived_stock"], "updated": True}

        # Quick restock pattern: "blender, 120" or "order 120 blender" or "restock blender 120"
        m_qty = re.search(r"\b(\d+)\b", low)
        if m_qty and not m_ord:
            qty = int(m_qty.group(1))
            name_q = re.sub(r"\b(order|restock|karna|hain|hai|honi|chahiye|quantity|qty|mujhe|ek|please|for)\b|\d+", " ", low)
            name_q = " ".join(name_q.replace(",", " ").split())
            if qty > 0 and name_q:
                matches = active_db.list_products(query=name_q)
                if matches:
                    prod = matches[0]
                    rows = _load_restocks()
                    entry = {
                        "id": f"RST-{uuid.uuid4().hex[:6].upper()}",
                        "created_by": "Staff Copilot",
                        "status": "pending_ceo",
                        "ordered_qty": qty,
                        "items": [{"sku": prod["sku"], "name": prod["name"], "requested_qty": qty}],
                    }
                    rows.insert(0, entry)
                    _save_restocks(rows)
                    log_event(log_file, "staff_copilot_restock_requested", level="INFO", restock_id=entry["id"], product=prod["name"], qty=qty)
                    return {
                        "reply": f"Restock request **{entry['id']}** for **{qty} x {prod['name']}** has been sent to the CEO!",
                        "tool_steps": ["using create_restock_request"],
                        "updated": True,
                    }
        return None

    @api.post("/staff/chat")
    def staff_chat_endpoint(req: ChatRequest, request: Request) -> dict[str, Any]:
        _require_staff(request)
        _check_rate_limit(request)
        thread_id = req.thread_id or ("staff_" + uuid.uuid4().hex[:8])
        fast = _try_fast_staff_action(req.message, _get_db())
        if fast is not None:
            return {"thread_id": thread_id, **fast}
        staff_agent = _get_staff_agent()
        cfg = {"configurable": {"thread_id": thread_id}}
        try:
            result = staff_agent.invoke({"messages": [{"role": "user", "content": req.message}]}, config=cfg)
        except Exception as exc:
            log_event(log_file, "error", level="ERROR", thread_id=thread_id, where="api:staff_chat", error=str(exc))
            raise HTTPException(status_code=503, detail="Staff Copilot is temporarily busy.") from exc
        steps = _extract_tool_steps(result)
        updated = any(
            s in " ".join(steps)
            for s in ("create_restock_request", "refill_arrived_stock", "update_order_status")
        )
        return {
            "thread_id": thread_id,
            "reply": _extract_reply(result),
            "tool_steps": steps,
            "updated": updated,
        }

    @api.post("/staff/chat/stream")
    def staff_chat_stream(req: ChatRequest, request: Request) -> StreamingResponse:
        _require_staff(request)
        _check_rate_limit(request)
        thread_id = req.thread_id or ("staff_" + uuid.uuid4().hex[:8])
        stream_headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        fast = _try_fast_staff_action(req.message, _get_db())

        if fast is not None or (state["model"] is not None and type(state["model"]).__name__ == "FakeChatModel"):
            res = {"thread_id": thread_id, **fast} if fast is not None else staff_chat_endpoint(req, request)

            def _fast_gen() -> Any:
                reply = str(res.get("reply") or "")
                words = reply.split(" ")
                for i in range(0, len(words), 2):
                    chunk = " ".join(words[i : i + 2]) + (" " if i + 2 < len(words) else "")
                    yield f"data: {json.dumps({'type': 'chunk', 'text': chunk})}\n\n"
                    time.sleep(0.015)
                yield f"data: {json.dumps({'type': 'done', 'payload': res})}\n\n"

            return StreamingResponse(_fast_gen(), media_type="text/event-stream", headers=stream_headers)

        def _stream_gen() -> Any:
            staff_agent = _get_staff_agent()
            cfg = {"configurable": {"thread_id": thread_id}}
            full_reply = ""
            steps: list[str] = []
            try:
                for chunk, meta in staff_agent.stream(
                    {"messages": [{"role": "user", "content": req.message}]},
                    config=cfg,
                    stream_mode="messages",
                ):
                    if isinstance(chunk, AIMessage):
                        if chunk.tool_calls:
                            for tc in chunk.tool_calls:
                                if tc.get("name"):
                                    steps.append(f"using {tc['name']}")
                        if chunk.content and not chunk.tool_calls:
                            piece = mask_pii(str(chunk.content))
                            if "qb-secret" in (full_reply + piece).lower():
                                continue
                            full_reply += piece
                            yield f"data: {json.dumps({'type': 'chunk', 'text': piece})}\n\n"
            except Exception as exc:
                log_event(log_file, "error", level="ERROR", thread_id=thread_id, where="api:staff_chat_stream", error=str(exc))
                err_msg = "Staff Copilot is temporarily busy."
                yield f"data: {json.dumps({'type': 'chunk', 'text': err_msg})}\n\n"
                yield f"data: {json.dumps({'type': 'done', 'payload': {'thread_id': thread_id, 'reply': err_msg, 'updated': False}})}\n\n"
                return
            updated = any(s in " ".join(steps) for s in ("create_restock_request", "refill_arrived_stock", "update_order_status"))
            yield f"data: {json.dumps({'type': 'done', 'payload': {'thread_id': thread_id, 'reply': full_reply, 'tool_steps': steps, 'updated': updated}})}\n\n"

        return StreamingResponse(_stream_gen(), media_type="text/event-stream", headers=stream_headers)

    # ── Staff & Admin (CEO) Endpoints ────────────────────────────────

    @api.get("/admin/refunds")
    def admin_list_refunds(request: Request) -> dict[str, list[dict[str, Any]]]:
        _require_admin(request)
        return {"refunds": _load_refunds()}

    @api.post("/admin/refunds/{refund_id}/decide")
    def admin_decide_refund(refund_id: str, req: RefundDecisionRequest, request: Request) -> dict[str, Any]:
        _require_admin(request)
        rows = _load_refunds()
        target = next((r for r in rows if r["id"] == refund_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Refund request not found.")
        target["status"] = "approved" if req.decision == "approve" else "rejected"
        _save_refunds(rows)
        if target.get("ticket_id"):
            if req.decision == "approve":
                _get_desk().reply(target["ticket_id"], f"Refund approved by Admin (Rs {target.get('amount', 0)}).")
                _get_desk().set_status(target["ticket_id"], "resolved")
            else:
                reject_refund_ticket(_get_desk(), target["ticket_id"], "Declined by Admin")
        log_event(log_file, "ceo_refund_decision", level="INFO", refund_id=refund_id, decision=req.decision)
        return {"ok": True, "refund": target}

    @api.get("/admin/stats")
    def admin_stats(request: Request) -> dict[str, Any]:
        _require_admin(request)
        active_db = _get_db()
        orders = active_db.list_all_orders()
        prods = active_db.list_products()
        users = active_db.list_profiles()
        restocks = _load_restocks()
        return {
            "total_orders": len(orders),
            "total_revenue": sum(int(o.get("total", 0)) for o in orders),
            "out_of_stock": sum(1 for p in prods if int(p.get("stock", 0)) <= 0),
            "staff_count": sum(1 for u in users if u.get("role") in {"staff", "admin"}),
            "pending_restocks": sum(1 for r in restocks if r.get("status") == "pending_ceo"),
            "orders": orders[:10],
        }

    @api.post("/admin/staff/create")
    def admin_create_staff_endpoint(req: CreateStaffRequest, request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            staff = _get_db().admin_create_staff(req.email, req.password, req.full_name)
            log_event(log_file, "staff_created", level="INFO", staff_id=staff.get("id"))
            return {"ok": True, "staff": staff}
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.post("/admin/products")
    def admin_create_product_endpoint(req: CreateProductRequest, request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            prod = _get_db().admin_create_product(
                req.sku, req.name, req.category, req.price, req.stock, req.is_fresh
            )
            log_event(log_file, "product_created", level="INFO", sku=prod.get("sku"))
            return {"ok": True, "product": prod}
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.get("/admin/users")
    def admin_list_users(request: Request, q: str = "") -> dict[str, list[dict[str, Any]]]:
        _require_admin(request)
        try:
            return {"users": _get_db().list_profiles(q)}
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.post("/admin/users/{user_id}/role")
    def admin_set_role(user_id: str, req: RoleUpdateRequest, request: Request) -> dict[str, Any]:
        _require_admin(request)
        try:
            updated = _get_db().update_user_role(user_id, req.role)
            log_event(log_file, "role_updated", level="INFO", target_user=user_id, role=req.role)
            return {"ok": True, "profile": updated}
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.get("/staff/orders")
    def staff_list_orders(request: Request) -> dict[str, list[dict[str, Any]]]:
        _require_staff(request)
        try:
            return {"orders": _get_db().list_all_orders()}
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.patch("/staff/orders/{order_id}/status")
    def staff_update_order_status(order_id: str, req: OrderStatusRequest, request: Request) -> dict[str, Any]:
        _require_staff(request)
        try:
            updated = _get_db().update_order_status(order_id, req.status)
            log_event(log_file, "order_status_updated", level="INFO", order_id=order_id, status=req.status)
            return {"ok": True, "order": updated}
        except SupabaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    @api.get("/restock-requests")
    def list_restock_requests(request: Request) -> dict[str, list[dict[str, Any]]]:
        _require_staff(request)
        return {"requests": _load_restocks()}

    @api.post("/restock-requests")
    def create_restock_request(req: RestockCreateRequest, request: Request) -> dict[str, Any]:
        user = _require_staff(request)
        if not req.items:
            raise HTTPException(status_code=400, detail="Select at least one item to restock.")
        rows = _load_restocks()
        entry = {
            "id": f"RST-{uuid.uuid4().hex[:6].upper()}",
            "created_by": user.get("full_name") or user.get("email") or user.get("id"),
            "status": "pending_ceo",
            "ordered_qty": 0,
            "items": [
                {"sku": str(it["sku"]), "name": str(it.get("name", it["sku"]))}
                for it in req.items
                if it.get("sku")
            ],
        }
        if not entry["items"]:
            raise HTTPException(status_code=400, detail="No valid items provided.")
        rows.insert(0, entry)
        _save_restocks(rows)
        log_event(log_file, "restock_requested", level="INFO", restock_id=entry["id"], count=len(entry["items"]))
        return {"ok": True, "request": entry}

    @api.post("/restock-requests/{req_id}/order")
    def ceo_order_restock(req_id: str, req: RestockOrderRequest, request: Request) -> dict[str, Any]:
        _require_admin(request)
        if req.qty <= 0:
            raise HTTPException(status_code=400, detail="Order quantity must be positive.")
        rows = _load_restocks()
        target = next((r for r in rows if r["id"] == req_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Restock request not found.")
        target["status"] = "ordered_arrived"
        target["ordered_qty"] = int(req.qty)
        _save_restocks(rows)
        log_event(log_file, "restock_ordered_by_ceo", level="INFO", restock_id=req_id, qty=req.qty)
        return {"ok": True, "request": target}

    @api.post("/restock-requests/{req_id}/refill")
    def staff_refill_restock(req_id: str, request: Request) -> dict[str, Any]:
        _require_staff(request)
        rows = _load_restocks()
        target = next((r for r in rows if r["id"] == req_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Restock request not found.")
        if target["status"] != "ordered_arrived":
            raise HTTPException(status_code=400, detail="Restock order has not arrived from CEO yet.")
        qty = int(target.get("ordered_qty", 25)) or 25
        for it in target["items"]:
            _get_db().refill_product_stock(it["sku"], qty)
        target["status"] = "refilled"
        _save_restocks(rows)
        log_event(log_file, "restock_refilled", level="INFO", restock_id=req_id, qty=qty)
        return {"ok": True, "request": target}

    return api


app = create_app()
