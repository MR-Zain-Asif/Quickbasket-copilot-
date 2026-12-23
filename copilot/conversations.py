"""PostgreSQL conversation checkpoints and pending refund decisions."""
from collections.abc import Iterator, MutableMapping
from contextlib import contextmanager
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from copilot.config import checkpoint_database_url


class ApprovalQueue(MutableMapping[str, dict[str, Any]]):
    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool

    def __getitem__(self, key: str) -> dict[str, Any]:
        with self.pool.connection() as conn:
            row = conn.execute("SELECT approval FROM qb_pending WHERE thread_id=%s", (key,)).fetchone()
        if row is None:
            raise KeyError(key)
        return row["approval"]

    def __setitem__(self, key: str, value: dict[str, Any]) -> None:
        with self.pool.connection() as conn:
            conn.execute(
                "INSERT INTO qb_pending VALUES (%s,%s) ON CONFLICT (thread_id) DO UPDATE SET approval=excluded.approval",
                (key, Jsonb(value)),
            )

    def __delitem__(self, key: str) -> None:
        with self.pool.connection() as conn:
            if not conn.execute("DELETE FROM qb_pending WHERE thread_id=%s", (key,)).rowcount:
                raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        with self.pool.connection() as conn:
            rows = conn.execute("SELECT thread_id FROM qb_pending").fetchall()
        return iter(row["thread_id"] for row in rows)

    def __len__(self) -> int:
        with self.pool.connection() as conn:
            return conn.execute("SELECT count(*) AS n FROM qb_pending").fetchone()["n"]

    def entries(self) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return [row["approval"] for row in conn.execute("SELECT approval FROM qb_pending")]


@contextmanager
def conversation_storage() -> Iterator[tuple[BaseCheckpointSaver | None, MutableMapping[str, dict[str, Any]]]]:
    url = checkpoint_database_url()
    if not url:
        yield None, {}
        return
    kwargs = {"autocommit": True, "prepare_threshold": None, "row_factory": dict_row,
              "options": "-c search_path=quickbasket_private"}
    with ConnectionPool(url, kwargs=kwargs, min_size=1, open=False) as pool:
        pool.wait()
        saver = PostgresSaver(pool)
        saver.setup()
        yield saver, ApprovalQueue(pool)
