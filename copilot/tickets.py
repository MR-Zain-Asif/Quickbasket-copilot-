"""SQLite-backed ticket desk, handover detection, and staff refund review (T1-T13)."""

from datetime import datetime
from pathlib import Path
import re
import sqlite3
from typing import Any

from copilot.safety import mask_pii
from copilot.store import Store, normalize_order_id
from copilot.triage import triage_message

REASONS: dict[str, str] = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}

STATUSES: set[str] = {
    "open",
    "in_progress",
    "waiting_on_customer",
    "resolved",
    "closed",
}

MOVES: dict[str, set[str]] = {
    "open": {"in_progress", "waiting_on_customer", "resolved"},
    "in_progress": {"waiting_on_customer", "resolved"},
    "waiting_on_customer": {"in_progress", "resolved"},
    "resolved": {"closed", "in_progress"},
    "closed": set(),
}

_PRIORITY_RANK: dict[str, int] = {"low": 0, "normal": 1, "high": 2, "urgent": 3}

_SAFETY_RE = re.compile(
    r"\b(?:fire|smoke|sparks?|shock|burnt?|poison(?:ing)?|vomit(?:ing)?|sick|hospital|aag|dhuaan?|bimaar|bimar|ulti)\b",
    re.IGNORECASE,
)

_LEGAL_PHRASES = (
    "lawyer",
    "wakeel",
    "court",
    "police",
    "legal",
    "viral",
    "social media",
    "facebook",
    "tiktok",
)

_HUMAN_PHRASES = (
    "human",
    "real person",
    "talk to someone",
    "talk to a person",
    "customer care",
    "manager",
    "agent se baat",
    "insaan se baat",
    "kisi se baat",
    "banday se baat",
)


def _higher_priority(p1: str, p2: str | None) -> str:
    if not p2 or p2 not in _PRIORITY_RANK:
        return p1
    return p1 if _PRIORITY_RANK[p1] >= _PRIORITY_RANK[p2] else p2


def detect_handover(text: str) -> str | None:
    """Detect safety, legal, or human-handover triggers in *text* (T4, T5, R21, R22)."""
    if not isinstance(text, str) or not text.strip():
        return None
    normalized = " ".join(text.lower().split())
    if _SAFETY_RE.search(normalized):
        return "safety"
    if any(phrase in normalized for phrase in _LEGAL_PHRASES):
        return "legal"
    if any(phrase in normalized for phrase in _HUMAN_PHRASES):
        return "asked_for_human"
    return None


class TicketDesk:
    """SQLite-persisted customer support ticket desk."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._db_path = str(db_path)
        self._mem_conn: sqlite3.Connection | None = None
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        if self._db_path == ":memory:":
            if self._mem_conn is None:
                self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._mem_conn.row_factory = sqlite3.Row
            return self._mem_conn
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _close(self, conn: sqlite3.Connection) -> None:
        if self._db_path != ":memory:":
            conn.close()

    def _init_db(self) -> None:
        conn = self._conn()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT UNIQUE NOT NULL,
                    customer_id TEXT NOT NULL,
                    order_id TEXT,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    chat_summary TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    staff_reply TEXT NOT NULL DEFAULT '',
                    internal_note TEXT NOT NULL DEFAULT '',
                    sku TEXT,
                    amount INTEGER,
                    refund_reason TEXT
                )
                """
            )
            conn.commit()
        finally:
            self._close(conn)

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        priority: str | None = None,
        order_id: str | None = None,
        chat_summary: str = "",
        refund: dict[str, Any] | None = None,
        triage_model: Any | None = None,
    ) -> dict[str, Any]:
        """Create a ticket or append a note to an existing open ticket (T2, T6, T7)."""
        if reason not in REASONS:
            return {"ok": False, "error": f"Invalid reason: {reason}"}

        cleaned_summary = mask_pii((summary or "").strip())
        if not (1 <= len(cleaned_summary) <= 200):
            return {"ok": False, "error": "Summary must be between 1 and 200 characters."}

        norm_order = normalize_order_id(order_id) if order_id else None
        if norm_order is None and order_id and re.match(r"^\s*#?qb[-\s]?[a-z0-9]{4,8}\s*$", order_id, re.IGNORECASE):
            cleaned_oid = re.sub(r"^\s*#?qb[-\s]?", "", order_id.strip(), flags=re.IGNORECASE).upper()
            norm_order = f"QB-{cleaned_oid}"
        final_priority = _higher_priority(REASONS[reason], priority)
        final_category = category or "other"

        if triage_model is not None:
            try:
                triaged = triage_message(cleaned_summary, triage_model)
                final_priority = _higher_priority(final_priority, triaged.priority)
                final_category = triaged.category
                if norm_order is None and triaged.order_id:
                    norm_order = triaged.order_id
            except Exception:
                pass

        masked_chat = mask_pii((chat_summary or "").strip())[:500]
        now = datetime.now().isoformat(timespec="seconds")

        conn = self._conn()
        try:
            # T7: check existing open ticket for same customer + order (or same reason without order)
            if norm_order:
                row = conn.execute(
                    """
                    SELECT ticket_id, status, internal_note FROM tickets
                    WHERE customer_id = ? AND order_id = ? AND status NOT IN ('resolved', 'closed')
                    ORDER BY id ASC LIMIT 1
                    """,
                    (customer_id, norm_order),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT ticket_id, status, internal_note FROM tickets
                    WHERE customer_id = ? AND order_id IS NULL AND reason = ? AND status NOT IN ('resolved', 'closed')
                    ORDER BY id ASC LIMIT 1
                    """,
                    (customer_id, reason),
                ).fetchone()

            if row is not None:
                existing_note = row["internal_note"] or ""
                addition = f"Follow-up ({reason}): {cleaned_summary}"
                updated_note = f"{existing_note}\n{addition}".strip() if existing_note else addition
                conn.execute(
                    "UPDATE tickets SET internal_note = ?, updated_at = ? WHERE ticket_id = ?",
                    (updated_note, now, row["ticket_id"]),
                )
                conn.commit()
                return {
                    "ok": True,
                    "ticket_id": row["ticket_id"],
                    "status": row["status"],
                    "existing": True,
                }

            count_row = conn.execute("SELECT COUNT(*) AS cnt FROM tickets").fetchone()
            next_num = int(count_row["cnt"]) + 1
            ticket_id = f"T-{next_num:04d}"

            sku = refund.get("sku") if refund else None
            amount = int(refund["amount"]) if refund and refund.get("amount") is not None else None
            refund_reason = refund.get("refund_reason") if refund else None

            conn.execute(
                """
                INSERT INTO tickets (
                    ticket_id, customer_id, order_id, category, priority, status, reason,
                    summary, chat_summary, created_at, updated_at, staff_reply, internal_note,
                    sku, amount, refund_reason
                ) VALUES (?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, '', '', ?, ?, ?)
                """,
                (
                    ticket_id,
                    customer_id,
                    norm_order,
                    final_category,
                    final_priority,
                    reason,
                    cleaned_summary,
                    masked_chat,
                    now,
                    now,
                    sku,
                    amount,
                    refund_reason,
                ),
            )
            conn.commit()
            return {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}
        finally:
            self._close(conn)

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        """Return all fields of a ticket, or None if not found."""
        conn = self._conn()
        try:
            row = conn.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
            return dict(row) if row is not None else None
        finally:
            self._close(conn)

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """Return customer-visible ticket fields only (T10)."""
        conn = self._conn()
        try:
            rows = conn.execute(
                """
                SELECT ticket_id, status, summary, order_id, staff_reply
                FROM tickets WHERE customer_id = ? ORDER BY id DESC
                """,
                (customer_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            self._close(conn)

    def open_tickets(self) -> list[dict[str, Any]]:
        """Return non-resolved/closed tickets ordered urgent-first, then oldest-first (T11)."""
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT * FROM tickets WHERE status NOT IN ('resolved', 'closed') ORDER BY id ASC"
            ).fetchall()
            items = [dict(r) for r in rows]
            items.sort(key=lambda r: (-_PRIORITY_RANK.get(r["priority"], 0), r["id"]))
            return items
        finally:
            self._close(conn)

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        """Transition ticket status if allowed by MOVES (T3)."""
        if status not in STATUSES:
            return {"ok": False, "error": f"Invalid status: {status}"}
        conn = self._conn()
        try:
            row = conn.execute("SELECT status FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
            if row is None:
                return {"ok": False, "error": f"Ticket not found: {ticket_id}"}
            current = row["status"]
            if status not in MOVES.get(current, set()):
                return {"ok": False, "error": f"Cannot move ticket from '{current}' to '{status}'."}
            now = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                "UPDATE tickets SET status = ?, updated_at = ? WHERE ticket_id = ?",
                (status, now, ticket_id),
            )
            conn.commit()
            return {"ok": True}
        finally:
            self._close(conn)

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Save staff reply and set status to waiting_on_customer (T11)."""
        conn = self._conn()
        try:
            row = conn.execute("SELECT status FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
            if row is None:
                return {"ok": False, "error": f"Ticket not found: {ticket_id}"}
            now = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                "UPDATE tickets SET staff_reply = ?, status = 'waiting_on_customer', updated_at = ? WHERE ticket_id = ?",
                (mask_pii(text.strip()), now, ticket_id),
            )
            conn.commit()
            return {"ok": True}
        finally:
            self._close(conn)

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Append to the internal staff note."""
        conn = self._conn()
        try:
            row = conn.execute("SELECT internal_note FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
            if row is None:
                return {"ok": False, "error": f"Ticket not found: {ticket_id}"}
            existing = row["internal_note"] or ""
            updated = f"{existing}\n{text.strip()}".strip() if existing else text.strip()
            now = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                "UPDATE tickets SET internal_note = ?, updated_at = ? WHERE ticket_id = ?",
                (updated, now, ticket_id),
            )
            conn.commit()
            return {"ok": True}
        finally:
            self._close(conn)


def approve_refund_ticket(desk: TicketDesk, store: Store, ticket_id: str) -> dict[str, Any]:
    """Approve a refund_review ticket after re-checking all store refund rules (T11, R14)."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": f"Ticket not found: {ticket_id}"}
    if not ticket.get("order_id") or not ticket.get("sku"):
        return {"ok": False, "error": "Ticket does not have refund order/SKU details."}

    res = store.issue_refund(ticket["order_id"], ticket["sku"], ticket.get("refund_reason") or "damaged")
    if not res.get("ok"):
        return {"ok": False, "error": str(res.get("error", "Refund not eligible."))}

    desk.reply(ticket_id, f"Your refund {res['refund_id']} of Rs {res['amount']} has been approved and processed.")
    desk.set_status(ticket_id, "resolved")
    return {"ok": True, "refund_id": res["refund_id"], "amount": res["amount"]}


def reject_refund_ticket(desk: TicketDesk, ticket_id: str, reason: str) -> dict[str, Any]:
    """Reject a refund_review ticket with a staff reply and resolve it (T11)."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": f"Ticket not found: {ticket_id}"}
    desk.reply(ticket_id, f"Refund request declined: {reason}")
    desk.set_status(ticket_id, "resolved")
    return {"ok": True}
