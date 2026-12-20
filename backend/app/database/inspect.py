"""Optional, operator-run catalog inspection. Never prints credentials or row values."""

import json

from ..core.config import Settings
from .connection import read_only, vector_enabled


def main():
    config = Settings()
    try:
        with read_only(config) as conn:
            columns = conn.execute(
                """SELECT n.nspname AS schema_name, c.relname AS table_name, a.attname AS column_name,
                          pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type
                   FROM pg_catalog.pg_class c
                   JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                   JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid
                   WHERE c.relkind IN ('r','v','p','m') AND a.attnum > 0 AND NOT a.attisdropped
                     AND (c.relname = 'chunks' OR EXISTS (
                       SELECT 1 FROM pg_catalog.pg_attribute v
                       JOIN pg_catalog.pg_type t ON t.oid = v.atttypid
                       WHERE v.attrelid = c.oid AND t.typname = 'vector' AND NOT v.attisdropped))
                     AND has_table_privilege(c.oid, 'SELECT')
                   ORDER BY 1,2,a.attnum"""
            ).fetchall()
            print(
                json.dumps(
                    {"pgvector": vector_enabled(conn), "columns": columns}, indent=2
                )
            )
    except Exception:
        raise SystemExit(
            "Inspection failed. Check hybrid mode, the read-only login and Docker port locally."
        ) from None


if __name__ == "__main__":
    main()
