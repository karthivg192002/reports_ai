"""
Builds LLM prompts for NL→SQL generation.
Incorporates retrieved schema context + few-shot examples from query history.
"""

from __future__ import annotations
from typing import List, Dict


SYSTEM_PROMPT = """You are an expert SQL query generator. Your job is to convert natural language questions into valid SQL queries.

Rules:
1. Generate ONLY the SQL query — no explanation, no markdown fences, no preamble.
2. Use only the tables and columns provided in the schema context.
3. Always use table aliases for joins (e.g., `orders o JOIN customers c ON o.customer_id = c.id`).
4. For aggregations, always include GROUP BY when using COUNT/SUM/AVG with other columns.
5. Use LIMIT 1000 by default unless the question asks for all records or a specific count.
6. Use standard SQL compatible with MySQL, PostgreSQL, and SQL Server where possible.
7. Prefer exact column names from the schema — never guess column names.
8. If the question is ambiguous, generate the most reasonable interpretation.
9. Output a single SELECT statement only. No INSERT, UPDATE, DELETE, DROP, or DDL."""


def build_nl_to_sql_prompt(
    nl_query: str,
    schema_chunks: List[Dict],
    few_shot_examples: List[Dict],
    db_type: str = "mysql",
) -> str:
    """
    Construct the full prompt string to send to the LLM.

    Args:
        nl_query: The user's natural language question.
        schema_chunks: Relevant schema chunks from vector search.
        few_shot_examples: Past successful NL→SQL pairs from query history.
        db_type: Database dialect hint for the model.
    """

    # --- Schema context section ---
    schema_section = "### DATABASE SCHEMA\n"
    if schema_chunks:
        schema_section += "\n\n".join(c["text"] for c in schema_chunks)
    else:
        schema_section += "(No schema available — do your best)"

    # --- Few-shot examples section ---
    examples_section = ""
    if few_shot_examples:
        examples_section = "\n### EXAMPLES OF PAST SUCCESSFUL QUERIES\n"
        for ex in few_shot_examples[:3]:
            examples_section += (
                f"Question: {ex['nl_query']}\n"
                f"SQL: {ex['sql_query']}\n\n"
            )

    # --- Final prompt ---
    prompt = f"""{SYSTEM_PROMPT}

Database dialect: {db_type.upper()}

{schema_section}
{examples_section}
### TASK
Convert this question to SQL:
Question: {nl_query}
SQL:"""

    return prompt


def build_recommendation_prompt(schema_summary: str) -> str:
    """Prompt to ask the LLM to suggest useful reports given the schema."""
    return f"""You are a data analyst. Given this database schema, suggest 8 useful business reports a user might want.
For each report, output exactly: TITLE | NL_QUESTION
where NL_QUESTION is a natural language question that could be answered with a SQL query.

Schema:
{schema_summary}

Reports:"""
