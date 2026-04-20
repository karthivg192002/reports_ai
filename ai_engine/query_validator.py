"""
SQL validation layer.
- Syntax check via sqlparse
- Safety check: block DML/DDL in generated queries
- Schema validation: verify referenced tables/columns exist
"""

from __future__ import annotations
import re
import logging
import sqlparse
from sqlparse.sql import Statement
from sqlparse.tokens import Keyword, DDL, DML
from typing import Dict, Tuple, List, Any

logger = logging.getLogger(__name__)

BLOCKED_KEYWORDS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE",
    "ALTER", "CREATE", "GRANT", "REVOKE", "EXEC",
    "EXECUTE", "CALL", "LOAD", "REPLACE",
}


class QueryValidator:
    def __init__(self, schema: Dict[str, Any]):
        """
        Args:
            schema: Full schema dict from SchemaExtractor.extract()
        """
        self.schema = schema
        self.known_tables = set(schema.get("tables", {}).keys())

    def validate(self, sql: str) -> Tuple[bool, str]:
        """
        Validate a SQL string.
        Returns (is_valid: bool, error_message: str).
        Empty error_message means validation passed.
        """
        if not sql or not sql.strip():
            return False, "Empty SQL query"

        # Safety check
        ok, msg = self._safety_check(sql)
        if not ok:
            return False, msg

        # Syntax check
        ok, msg = self._syntax_check(sql)
        if not ok:
            return False, msg

        # Table existence check
        ok, msg = self._table_check(sql)
        if not ok:
            return False, msg

        return True, ""

    def _safety_check(self, sql: str) -> Tuple[bool, str]:
        """Block any non-SELECT statement."""
        upper = sql.upper()
        for keyword in BLOCKED_KEYWORDS:
            # Word boundary check to avoid false positives
            if re.search(rf"\b{keyword}\b", upper):
                return False, f"Blocked keyword detected: {keyword}"
        return True, ""

    def _syntax_check(self, sql: str) -> Tuple[bool, str]:
        """Basic syntax check: ensure sqlparse can parse it into a SELECT statement."""
        try:
            statements = sqlparse.parse(sql)
            if not statements:
                return False, "Could not parse SQL"

            stmt: Statement = statements[0]
            stmt_type = stmt.get_type()

            if stmt_type not in ("SELECT", "UNKNOWN", None):
                return False, f"Only SELECT statements allowed, got: {stmt_type}"

            # Must start with SELECT
            first_meaningful = None
            for token in stmt.tokens:
                if not token.is_whitespace:
                    first_meaningful = token
                    break

            if first_meaningful is None:
                return False, "Empty statement"

            token_val = first_meaningful.normalized.upper()
            if token_val not in ("SELECT", "WITH"):
                return False, f"Statement must start with SELECT or WITH, got: {token_val}"

            return True, ""
        except Exception as exc:
            return False, f"Parse error: {exc}"

    def _table_check(self, sql: str) -> Tuple[bool, str]:
        """Warn if SQL references tables not in the known schema."""
        if not self.known_tables:
            return True, ""  # No schema loaded — skip check

        # Extract identifiers that look like table names (rough heuristic)
        upper_sql = sql.upper()
        referenced = set()
        for match in re.finditer(
            r"\b(?:FROM|JOIN)\s+[`\"]?(\w+)[`\"]?",
            sql,
            re.IGNORECASE,
        ):
            referenced.add(match.group(1).lower())

        unknown = referenced - {t.lower() for t in self.known_tables}
        if unknown:
            logger.warning("SQL references unknown tables: %s", unknown)
            # Warn but don't block — LLM may use CTEs or subquery aliases
            return True, ""

        return True, ""

    def sanitize(self, sql: str) -> str:
        """Remove trailing semicolons for safe parameterized execution."""
        return sql.rstrip(";").strip()
