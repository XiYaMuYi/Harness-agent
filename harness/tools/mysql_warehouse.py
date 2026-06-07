from __future__ import annotations

import re
from typing import Any

_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|GRANT|REVOKE|CALL|LOAD)\b",
    re.IGNORECASE,
)
_MAX_ROWS = 100


def _validate_sql(sql: str) -> str | None:
    s = sql.strip().rstrip(";")
    if ";" in s:
        return "only single statement allowed"
    if not re.match(r"^\s*SELECT\b", s, re.IGNORECASE):
        return "only SELECT allowed"
    if _FORBIDDEN.search(s):
        return "forbidden keyword in SQL"
    return None


async def query(action_input: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    sql = (action_input.get("sql") or action_input.get("query") or "").strip()
    if not sql:
        return {
            "observation": "mysql_query: provide sql (SELECT only)",
            "rows": [],
            "final": True,
        }
    err = _validate_sql(sql)
    if err:
        return {"observation": f"mysql_query rejected: {err}", "rows": [], "final": True}

    host = config.get("host") or "127.0.0.1"
    port = int(config.get("port") or 3306)
    user = config.get("user") or ""
    password = config.get("password") or ""
    database = config.get("database") or ""

    if not user:
        return {
            "observation": "mysql_query: HARNESS_MYSQL_USER not configured",
            "rows": [],
            "final": True,
        }

    try:
        import pymysql
    except ImportError:
        return {
            "observation": "mysql_query: pip install pymysql",
            "rows": [],
            "final": True,
        }

    try:
        conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=database or None,
            charset="utf8mb4",
            connect_timeout=10,
            read_timeout=30,
            cursorclass=pymysql.cursors.DictCursor,
        )
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                rows = cur.fetchmany(_MAX_ROWS)
        finally:
            conn.close()
    except Exception as e:
        return {"observation": f"mysql error: {e}", "rows": [], "final": True}

    preview = str(rows)[:4000]
    return {
        "observation": preview,
        "rows": rows,
        "row_count": len(rows),
        "final": True,
    }