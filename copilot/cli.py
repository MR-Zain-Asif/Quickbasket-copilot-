"""Terminal CLI for QuickBasket Support Copilot (chat and logs)."""

import argparse
import json
import uuid
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.types import Command

from copilot.agent import build_agent
import os
from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.knowledge import build_index
from copilot.logs import log_event, summarize_logs
from copilot.store import Store
from copilot.tickets import TicketDesk, approve_refund_ticket, reject_refund_ticket
from copilot.triage import triage_message

DEFAULT_LOG_PATH = Path("logs/copilot.jsonl")


def _print_summary(log_path: Path) -> None:
    summary = summarize_logs(log_path)
    print("QuickBasket Log Summary")
    print("-" * 30)
    for key, val in summary.items():
        print(f"{key:18s}: {val}")


def _print_last_lines(log_path: Path, count: int) -> None:
    if not log_path.exists():
        print(f"No log file found at {log_path}")
        return
    lines = log_path.read_text(encoding="utf-8").splitlines()
    for line in lines[-count:]:
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            print(line)
            continue
        time_str = entry.get("time", "")
        level = entry.get("level", "")
        event = entry.get("event", "")
        thread_id = entry.get("thread_id", "-")
        details = {k: v for k, v in entry.items() if k not in ("time", "level", "event", "thread_id")}
        print(f"[{time_str}] {level:7s} {event} (thread={thread_id}) {details}")


def _prompt_staff_decisions(
    interrupts: list[Any],
    log_path: Path,
    thread_id: str,
) -> list[dict[str, Any]]:
    decisions: list[dict[str, Any]] = []
    for item in interrupts:
        value = getattr(item, "value", item)
        requests = value.get("action_requests", []) if isinstance(value, dict) else []
        for req in requests:
            tool_name = req.get("name", "issue_refund")
            args = req.get("args", {})
            print(f"\n[Staff approval required] {tool_name}({args})")
            choice = input("Approve or reject? [a/r]: ").strip().lower()
            if choice in ("a", "approve", "y", "yes"):
                reason = input("Reason (optional): ").strip() or "approved by staff"
                log_event(
                    log_path,
                    "approval",
                    level="INFO",
                    thread_id=thread_id,
                    tool=tool_name,
                    decision="approve",
                    reason=reason,
                )
                decisions.append({"type": "approve"})
            else:
                reason = input("Rejection reason: ").strip() or "rejected by staff"
                log_event(
                    log_path,
                    "approval",
                    level="INFO",
                    thread_id=thread_id,
                    tool=tool_name,
                    decision="reject",
                    reason=reason,
                )
                decisions.append({"type": "reject", "message": reason})
    return decisions


def _run_turn(
    agent: Any,
    payload: Any,
    config: dict[str, Any],
    log_path: Path,
    thread_id: str,
) -> str:
    final_reply = ""
    current_input = payload

    while True:
        interrupts: list[Any] = []
        for chunk in agent.stream(current_input, config=config, stream_mode="updates"):
            if "__interrupt__" in chunk:
                interrupts.extend(chunk["__interrupt__"])
                continue
            for update in chunk.values():
                if not isinstance(update, dict):
                    continue
                for msg in update.get("messages", []):
                    if isinstance(msg, AIMessage) and msg.tool_calls:
                        for tc in msg.tool_calls:
                            print(f"  -> using tool: {tc['name']}({tc['args']})")
                    elif isinstance(msg, AIMessage) and msg.content:
                        final_reply = str(msg.content)

        if not interrupts:
            break
        decisions = _prompt_staff_decisions(interrupts, log_path, thread_id)
        current_input = Command(resume={"decisions": decisions})

    return final_reply


def _run_chat(log_path: Path) -> None:
    model = get_model()
    store = Store()
    agent = build_agent(model=model, store=store, log_path=log_path)

    thread_id = uuid.uuid4().hex[:8]
    print("QuickBasket Support Copilot. Type 'new' for a new chat, 'exit' to quit.")
    print(f"[Chat {thread_id}]")

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if user_input.lower() == "exit":
            print("Goodbye!")
            break
        if user_input.lower() == "new":
            thread_id = uuid.uuid4().hex[:8]
            print(f"\n[Started new chat {thread_id}]")
            continue

        config: dict[str, Any] = {"configurable": {"thread_id": thread_id}}
        final_reply = _run_turn(
            agent,
            {"messages": [{"role": "user", "content": user_input}]},
            config,
            log_path,
            thread_id,
        )
        if final_reply:
            print(f"Copilot: {final_reply}")


def main() -> None:
    """Entry point for `python -m copilot.cli`."""
    parser = argparse.ArgumentParser(prog="copilot.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("chat", help="Start interactive support chat")

    logs_parser = subparsers.add_parser("logs", help="View log summary or recent lines")
    logs_parser.add_argument("--last", type=int, default=None, help="Show last N log lines")

    triage_parser = subparsers.add_parser("triage", help="Classify one customer message")
    triage_parser.add_argument("message", help="Customer message to triage")

    subparsers.add_parser("rebuild-index", help="Rebuild the Weaviate help center index")

    staff_parser = subparsers.add_parser("staff", help="Staff ticket desk commands")
    staff_sub = staff_parser.add_subparsers(dest="staff_cmd", required=True)
    staff_sub.add_parser("tickets", help="List open tickets (urgent first)")
    p_ticket = staff_sub.add_parser("ticket", help="Show full details of one ticket")
    p_ticket.add_argument("ticket_id")
    p_reply = staff_sub.add_parser("reply", help="Reply to a ticket")
    p_reply.add_argument("ticket_id")
    p_reply.add_argument("text")
    p_status = staff_sub.add_parser("status", help="Change a ticket status")
    p_status.add_argument("ticket_id")
    p_status.add_argument("status")
    p_approve = staff_sub.add_parser("approve", help="Approve a refund ticket")
    p_approve.add_argument("ticket_id")
    p_reject = staff_sub.add_parser("reject", help="Reject a refund ticket")
    p_reject.add_argument("ticket_id")
    p_reject.add_argument("reason")

    args = parser.parse_args()
    if args.command == "chat":
        _run_chat(DEFAULT_LOG_PATH)
    elif args.command == "logs":
        if args.last is not None:
            _print_last_lines(DEFAULT_LOG_PATH, args.last)
        else:
            _print_summary(DEFAULT_LOG_PATH)
    elif args.command == "triage":
        model = get_model()
        result = triage_message(args.message, model)
        print(result.model_dump_json(indent=2))
    elif args.command == "rebuild-index":
        collection = os.getenv("WEAVIATE_COLLECTION", "QuickBasketHelp").strip() or "QuickBasketHelp"
        emb = get_embeddings()
        client = get_vector_client()
        try:
            res = build_index(client, emb, collection=collection)
            print(f"Indexed {res['pages']} pages ({res['chunks']} chunks) into '{collection}'.")
        finally:
            client.close()
    elif args.command == "staff":
        db_path = os.getenv("DB_PATH", "db/quickbasket.db").strip() or "db/quickbasket.db"
        desk = TicketDesk(db_path)
        if args.staff_cmd == "tickets":
            tickets = desk.open_tickets()
            if not tickets:
                print("No open tickets.")
            for t in tickets:
                print(f"{t['ticket_id']} [{t['priority'].upper()}] ({t['status']}) {t['customer_id']} - {t['summary']}")
        elif args.staff_cmd == "ticket":
            t = desk.get(args.ticket_id)
            print(json.dumps(t, indent=2) if t else f"Ticket not found: {args.ticket_id}")
        elif args.staff_cmd == "reply":
            res = desk.reply(args.ticket_id, args.text)
            if res.get("ok"):
                log_event(DEFAULT_LOG_PATH, "ticket_updated", level="INFO", ticket_id=args.ticket_id, status="waiting_on_customer")
                print(f"Replied to {args.ticket_id} (status: waiting_on_customer).")
            else:
                print(f"Error: {res.get('error')}")
        elif args.staff_cmd == "status":
            res = desk.set_status(args.ticket_id, args.status)
            if res.get("ok"):
                log_event(DEFAULT_LOG_PATH, "ticket_updated", level="INFO", ticket_id=args.ticket_id, status=args.status)
                print(f"Updated {args.ticket_id} to {args.status}.")
            else:
                print(f"Error: {res.get('error')}")
        elif args.staff_cmd == "approve":
            store = Store(db_path=db_path)
            res = approve_refund_ticket(desk, store, args.ticket_id)
            if res.get("ok"):
                log_event(DEFAULT_LOG_PATH, "refund_paid", level="INFO", refund_id=res["refund_id"], amount=res["amount"])
                log_event(DEFAULT_LOG_PATH, "ticket_updated", level="INFO", ticket_id=args.ticket_id, status="resolved")
                print(f"Approved {args.ticket_id}: {res['refund_id']} (Rs {res['amount']}).")
            else:
                print(f"Error: {res.get('error')}")
        elif args.staff_cmd == "reject":
            res = reject_refund_ticket(desk, args.ticket_id, args.reason)
            if res.get("ok"):
                log_event(DEFAULT_LOG_PATH, "ticket_updated", level="INFO", ticket_id=args.ticket_id, status="resolved")
                print(f"Rejected {args.ticket_id}.")
            else:
                print(f"Error: {res.get('error')}")


if __name__ == "__main__":
    main()
