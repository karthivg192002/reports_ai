"""
Auto-reads database schema including tables, columns, types,
primary keys, and foreign key relationships.
"""

from __future__ import annotations
import logging
from typing import Dict, List, Any
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


class SchemaExtractor:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.inspector = inspect(engine)

    def extract(self) -> Dict[str, Any]:
        """Return full schema dict: {tables, relationships, summary}."""
        tables = {}
        for table_name in self.inspector.get_table_names():
            tables[table_name] = self._extract_table(table_name)

        relationships = self._extract_relationships(tables)
        summary = self._build_summary(tables, relationships)

        return {
            "tables": tables,
            "relationships": relationships,
            "summary": summary,
        }

    def _extract_table(self, table_name: str) -> Dict[str, Any]:
        columns = []
        for col in self.inspector.get_columns(table_name):
            columns.append({
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col.get("nullable", True),
                "default": str(col.get("default", "")),
            })

        pk_info = self.inspector.get_pk_constraint(table_name)
        primary_keys = pk_info.get("constrained_columns", []) if pk_info else []

        indices = []
        for idx in self.inspector.get_indexes(table_name):
            indices.append({
                "name": idx["name"],
                "columns": idx["column_names"],
                "unique": idx.get("unique", False),
            })

        row_count = self._get_row_count(table_name)

        return {
            "columns": columns,
            "primary_keys": primary_keys,
            "indices": indices,
            "row_count": row_count,
        }

    def _extract_relationships(self, tables: Dict) -> List[Dict]:
        relationships = []
        for table_name in tables:
            for fk in self.inspector.get_foreign_keys(table_name):
                relationships.append({
                    "from_table": table_name,
                    "from_columns": fk["constrained_columns"],
                    "to_table": fk["referred_table"],
                    "to_columns": fk["referred_columns"],
                })
        return relationships

    def _get_row_count(self, table_name: str) -> int:
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text(f"SELECT COUNT(*) FROM `{table_name}`")  # backtick works for MySQL
                )
                return result.scalar() or 0
        except Exception:
            try:
                with self.engine.connect() as conn:
                    result = conn.execute(
                        text(f'SELECT COUNT(*) FROM "{table_name}"')
                    )
                    return result.scalar() or 0
            except Exception:
                return -1

    def _build_summary(self, tables: Dict, relationships: List) -> str:
        """Build a human-readable schema description for LLM context."""
        lines = []
        for tname, tinfo in tables.items():
            col_parts = []
            for col in tinfo["columns"]:
                pk_marker = " (PK)" if col["name"] in tinfo["primary_keys"] else ""
                col_parts.append(f"{col['name']} {col['type']}{pk_marker}")
            lines.append(f"Table `{tname}` ({tinfo['row_count']} rows): {', '.join(col_parts)}")

        for rel in relationships:
            fc = ", ".join(rel["from_columns"])
            tc = ", ".join(rel["to_columns"])
            lines.append(
                f"FK: `{rel['from_table']}`.{fc} → `{rel['to_table']}`.{tc}"
            )

        return "\n".join(lines)

    def get_schema_chunks(self) -> List[Dict[str, str]]:
        """Return per-table chunks suitable for vector embedding."""
        schema = self.extract()
        chunks = []

        for tname, tinfo in schema["tables"].items():
            col_desc = ", ".join(
                f"{c['name']} ({c['type']})" for c in tinfo["columns"]
            )
            pks = ", ".join(tinfo["primary_keys"])
            text_chunk = (
                f"Table: {tname}\n"
                f"Columns: {col_desc}\n"
                f"Primary Keys: {pks}\n"
                f"Row Count: {tinfo['row_count']}"
            )
            # Add FK context
            fk_lines = [
                f"{r['from_table']}.{r['from_columns']} → {r['to_table']}.{r['to_columns']}"
                for r in schema["relationships"]
                if r["from_table"] == tname or r["to_table"] == tname
            ]
            if fk_lines:
                text_chunk += "\nRelationships: " + "; ".join(fk_lines)

            chunks.append({
                "id": tname,
                "text": text_chunk,
                "table": tname,
            })

        return chunks
