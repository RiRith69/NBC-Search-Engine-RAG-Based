"""All database access is opt-in. No setup, schema changes or model registration."""

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from ..core.config import Settings


class Unavailable(Exception):
    """A service dependency is unavailable. Keep internal errors out of responses."""


@contextmanager
def read_only(settings: Settings) -> Iterator[psycopg.Connection]:
    if settings.search_mode != "hybrid" or not settings.database_url:
        raise Unavailable()
    # Use a SELECT-only role as well. The adapter must use this connection.
    with psycopg.connect(
        settings.database_url.get_secret_value(),
        options="-c default_transaction_read_only=on",
        connect_timeout=5,
        row_factory=dict_row,
    ) as conn:
        conn.read_only = True
        if (
            conn.execute("SHOW transaction_read_only").fetchone()[
                "transaction_read_only"
            ]
            != "on"
        ):
            raise Unavailable()
        yield conn


def vector_enabled(conn: psycopg.Connection) -> bool:
    return (
        conn.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'").fetchone()
        is not None
    )
