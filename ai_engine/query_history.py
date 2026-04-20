"""
SQLite-backed store for query history and learning layer.
Tracks NL queries, generated SQL, execution results, and user feedback.
"""

from __future__ import annotations
import sqlite3
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class QueryHistory:
    def __init__(self, db_path: str = "./query_history.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS query_log (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    nl_query    TEXT NOT NULL,
                    sql_query   TEXT,
                    db_config   TEXT,
                    success     INTEGER DEFAULT 0,
                    error_msg   TEXT,
                    row_count   INTEGER,
                    feedback    INTEGER DEFAULT 0,  -- -1 bad, 0 none, 1 good
                    created_at  TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS saved_reports (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    name        TEXT NOT NULL,
                    nl_query    TEXT NOT NULL,
                    sql_query   TEXT NOT NULL,
                    chart_type  TEXT,
                    created_at  TEXT NOT NULL
                )
            """)
            conn.commit()

    def log_query(
        self,
        nl_query: str,
        sql_query: Optional[str],
        db_config_fingerprint: str,
        success: bool,
        error_msg: Optional[str] = None,
        row_count: int = 0,
    ) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """INSERT INTO query_log
                   (nl_query, sql_query, db_config, success, error_msg, row_count, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    nl_query,
                    sql_query,
                    db_config_fingerprint,
                    1 if success else 0,
                    error_msg,
                    row_count,
                    datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()
            return cursor.lastrowid

    def update_feedback(self, query_id: int, feedback: int) -> None:
        """feedback: 1=good, -1=bad"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE query_log SET feedback = ? WHERE id = ?",
                (feedback, query_id),
            )
            conn.commit()

    def get_successful_queries(self, limit: int = 50) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT nl_query, sql_query, row_count
                   FROM query_log
                   WHERE success = 1 AND feedback >= 0
                   ORDER BY created_at DESC
                   LIMIT ?""",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_similar_queries(self, nl_query: str, limit: int = 3) -> List[Dict]:
        """Simple keyword-based similarity for few-shot examples."""
        words = set(nl_query.lower().split())
        candidates = self.get_successful_queries(limit=100)
        scored = []
        for c in candidates:
            c_words = set(c["nl_query"].lower().split())
            score = len(words & c_words) / max(len(words | c_words), 1)
            if score > 0.2:
                scored.append((score, c))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:limit]]

    def save_report(self, name: str, nl_query: str, sql_query: str, chart_type: str = "") -> int:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """INSERT INTO saved_reports (name, nl_query, sql_query, chart_type, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (name, nl_query, sql_query, chart_type, datetime.utcnow().isoformat()),
            )
            conn.commit()
            return cursor.lastrowid

    def list_saved_reports(self) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM saved_reports ORDER BY created_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_popular_queries(self, limit: int = 10) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT nl_query, COUNT(*) as frequency, AVG(row_count) as avg_rows
                   FROM query_log WHERE success = 1
                   GROUP BY nl_query
                   ORDER BY frequency DESC
                   LIMIT ?""",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
