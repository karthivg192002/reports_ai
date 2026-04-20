"""
ReportsAI Python SDK — plug into any Python product.
Wraps the AI Reporting Engine REST API.

Usage:
    sdk = ReportsAI(base_url="http://localhost:8000")
    sdk.connect(db_type="postgresql", host="localhost", port=5432,
                database="mydb", username="user", password="pass")
    result = sdk.query("Show top 10 customers by total revenue")
    print(result["rows"])
    print(result["sql"])
"""

from __future__ import annotations
import requests
from typing import Any, Dict, List, Literal, Optional


class ReportsAI:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        session_id: str = "default",
        timeout: int = 120,
    ):
        self.base_url = base_url.rstrip("/")
        self.session_id = session_id
        self.timeout = timeout
        self._session = requests.Session()

    def _get(self, path: str, params: Optional[Dict] = None) -> Dict:
        resp = self._session.get(
            f"{self.base_url}{path}",
            params=params,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def _post(self, path: str, body: Dict) -> Dict:
        resp = self._session.post(
            f"{self.base_url}{path}",
            json=body,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def connect(
        self,
        db_type: Literal["mysql", "postgresql", "mssql"],
        host: str,
        port: int,
        database: str,
        username: str,
        password: str,
    ) -> Dict:
        """Connect to a database and index its schema."""
        return self._post("/connect-db", {
            "db_type": db_type,
            "host": host,
            "port": port,
            "database": database,
            "username": username,
            "password": password,
            "session_id": self.session_id,
        })

    def get_schema(self) -> Dict:
        """Retrieve full schema for the connected database."""
        return self._get("/schema", params={"session_id": self.session_id})

    def query(self, nl_query: str, max_rows: int = 1000) -> Dict:
        """
        Run a natural language query.
        Returns: { sql, columns, rows, chart_data, query_id }
        """
        return self._post("/query", {
            "nl_query": nl_query,
            "session_id": self.session_id,
            "max_rows": max_rows,
        })

    def get_recommendations(self) -> List[Dict]:
        """Get report recommendations based on the current schema."""
        data = self._get("/recommendations", params={"session_id": self.session_id})
        return data.get("recommendations", [])

    def feedback(self, query_id: int, feedback: Literal[1, -1]) -> Dict:
        """Submit feedback: 1=helpful, -1=not helpful."""
        return self._post("/feedback", {"query_id": query_id, "feedback": feedback})

    def save_report(self, name: str, nl_query: str, sql_query: str, chart_type: str = "table") -> Dict:
        """Save a named report."""
        return self._post("/save-report", {
            "name": name,
            "nl_query": nl_query,
            "sql_query": sql_query,
            "chart_type": chart_type,
            "session_id": self.session_id,
        })

    def get_saved_reports(self) -> List[Dict]:
        """List all saved reports."""
        data = self._get("/saved-reports")
        return data.get("reports", [])

    def export_url(self, fmt: Literal["csv", "excel"] = "csv") -> str:
        """Return download URL for last query result."""
        return f"{self.base_url}/export/{fmt}?session_id={self.session_id}"

    def health(self) -> Dict:
        return self._get("/health")


# ─── Quick demo ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import json

    sdk = ReportsAI(base_url="http://localhost:8000")

    print("Health:", sdk.health())

    sdk.connect(
        db_type="mysql",
        host="localhost",
        port=3306,
        database="ecommerce",
        username="root",
        password="secret",
    )

    result = sdk.query("Show top 5 products by total revenue")
    print("SQL:", result["sql"])
    print("Rows:", json.dumps(result["rows"][:3], indent=2))
