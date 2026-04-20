"""
Report Recommendation Engine.
Combines:
  1. Rule-based patterns matched against schema column/table names
  2. Embedding similarity against a catalog of universal report templates
  3. Popular queries from query history
"""

from __future__ import annotations
import logging
import re
from typing import List, Dict, Any
from embeddings import EmbeddingService

logger = logging.getLogger(__name__)

# Universal report template catalog
REPORT_TEMPLATES = [
    {
        "title": "Top Selling Products",
        "description": "Products ranked by total sales volume or revenue",
        "nl_query": "Show top 10 products by total sales quantity",
        "required_patterns": ["product", "sale", "order", "revenue", "quantity"],
        "chart_type": "bar",
    },
    {
        "title": "Monthly Revenue Trend",
        "description": "Revenue aggregated by month over time",
        "nl_query": "Show total revenue grouped by month for the current year",
        "required_patterns": ["revenue", "sale", "amount", "total", "date", "order"],
        "chart_type": "line",
    },
    {
        "title": "Customer Acquisition Over Time",
        "description": "New customers registered per month",
        "nl_query": "How many new customers registered each month?",
        "required_patterns": ["customer", "user", "member", "created", "registered"],
        "chart_type": "line",
    },
    {
        "title": "Inactive Users",
        "description": "Users who have not logged in or interacted recently",
        "nl_query": "List users who have not logged in for more than 30 days",
        "required_patterns": ["user", "login", "active", "last_login", "session"],
        "chart_type": "table",
    },
    {
        "title": "Inventory Low Stock Alert",
        "description": "Products with stock quantity below threshold",
        "nl_query": "Show products with stock quantity less than 10",
        "required_patterns": ["stock", "inventory", "quantity", "product", "item"],
        "chart_type": "table",
    },
    {
        "title": "Order Status Distribution",
        "description": "Count of orders by status (pending, shipped, delivered, cancelled)",
        "nl_query": "Show count of orders grouped by status",
        "required_patterns": ["order", "status", "pending", "shipped", "delivered"],
        "chart_type": "pie",
    },
    {
        "title": "Revenue by Category",
        "description": "Total revenue broken down by product category",
        "nl_query": "Show total revenue by product category",
        "required_patterns": ["category", "product", "revenue", "sale", "amount"],
        "chart_type": "bar",
    },
    {
        "title": "Average Order Value",
        "description": "Average transaction value over time",
        "nl_query": "What is the average order value per month?",
        "required_patterns": ["order", "amount", "total", "value", "average"],
        "chart_type": "line",
    },
    {
        "title": "Top Customers by Spending",
        "description": "Customers ranked by total spend",
        "nl_query": "Show top 10 customers by total amount spent",
        "required_patterns": ["customer", "order", "amount", "spending", "revenue"],
        "chart_type": "bar",
    },
    {
        "title": "Employee Performance",
        "description": "Performance metrics per employee or department",
        "nl_query": "Show total sales amount by employee",
        "required_patterns": ["employee", "staff", "agent", "sales", "department"],
        "chart_type": "bar",
    },
    {
        "title": "Daily Active Users",
        "description": "Count of unique active users per day",
        "nl_query": "How many unique users were active each day in the last 30 days?",
        "required_patterns": ["user", "session", "activity", "login", "daily"],
        "chart_type": "line",
    },
    {
        "title": "Failed Transactions",
        "description": "Payment or transaction failures over time",
        "nl_query": "Show count of failed transactions by day",
        "required_patterns": ["transaction", "payment", "failed", "error", "status"],
        "chart_type": "bar",
    },
]


class RecommendationEngine:
    def __init__(self):
        self.embedding_service = EmbeddingService()
        self._template_embeddings = None

    def _get_template_embeddings(self):
        if self._template_embeddings is None:
            texts = [
                f"{t['title']} {t['description']} {' '.join(t['required_patterns'])}"
                for t in REPORT_TEMPLATES
            ]
            self._template_embeddings = self.embedding_service.embed_batch(texts)
        return self._template_embeddings

    def _schema_tokens(self, schema: Dict[str, Any]) -> set:
        """Extract all meaningful tokens from schema (table names, column names)."""
        tokens = set()
        for tname, tinfo in schema.get("tables", {}).items():
            tokens.update(re.split(r"[_\s]", tname.lower()))
            for col in tinfo.get("columns", []):
                tokens.update(re.split(r"[_\s]", col["name"].lower()))
        return tokens

    def recommend(
        self,
        schema: Dict[str, Any],
        query_history: List[Dict],
        top_k: int = 6,
    ) -> List[Dict]:
        """
        Return top-k report recommendations for the given schema.
        Combines rule-based pattern matching + embedding similarity.
        """
        schema_tokens = self._schema_tokens(schema)
        template_embeddings = self._get_template_embeddings()

        # Build schema description embedding for similarity
        schema_desc = " ".join(schema_tokens)
        if not schema_desc.strip():
            return REPORT_TEMPLATES[:top_k]

        schema_vec = self.embedding_service.embed(schema_desc)
        scored = []

        for i, template in enumerate(REPORT_TEMPLATES):
            # Rule-based score: how many required pattern words match schema tokens
            pattern_matches = sum(
                1 for p in template["required_patterns"]
                if any(p in token for token in schema_tokens)
            )
            rule_score = pattern_matches / max(len(template["required_patterns"]), 1)

            # Embedding similarity
            emb_score = self.embedding_service.similarity(
                schema_vec, template_embeddings[i]
            )

            # Combined score
            combined = 0.6 * rule_score + 0.4 * emb_score
            scored.append((combined, template))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = [t for _, t in scored[:top_k]]

        # Inject popular queries from history as custom recommendations
        popular = [
            {
                "title": f"Frequent: {h['nl_query'][:50]}",
                "description": f"Run {int(h['frequency'])} times, avg {int(h.get('avg_rows', 0))} rows",
                "nl_query": h["nl_query"],
                "chart_type": "table",
                "is_popular": True,
            }
            for h in query_history[:2]
        ]

        return popular + results[:top_k - len(popular)]
