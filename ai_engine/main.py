"""
FastAPI application — self-hosted AI reporting engine.
Endpoints:
  POST /connect-db        → connect & index schema
  GET  /schema            → retrieve schema for connected db
  POST /query             → NL → SQL → execute → return results
  GET  /recommendations   → get report recommendations
  POST /feedback          → record query feedback
  POST /save-report       → persist a named report
  GET  /saved-reports     → list saved reports
  GET  /export/{fmt}      → download last result as CSV or Excel
  GET  /health            → system health check
"""

from __future__ import annotations
import logging
import os
import io
import json
import hashlib
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import text

from db_connector import DBConfig, DBConnector
from schema_extractor import SchemaExtractor
from vector_store import VectorStore
from nl_to_sql import NLToSQL
from query_validator import QueryValidator
from recommendation_engine import RecommendationEngine
from query_history import QueryHistory
from prompt_builder import build_nl_to_sql_prompt, build_recommendation_prompt
from llm_router import build_router_from_env

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── Singleton services ────────────────────────────────────────────────────────

vector_store = VectorStore(persist_dir=os.getenv("CHROMA_PERSIST_DIR", "./chroma_db"))

_router = build_router_from_env()
nl_to_sql = NLToSQL(router=_router)

recommendation_engine = RecommendationEngine()
query_history = QueryHistory(db_path=os.getenv("HISTORY_DB_PATH", "./query_history.db"))

# In-memory state: stores last connected db config + last query result per session
# Production: replace with Redis
_active_sessions: Dict[str, Dict] = {}
_last_results: Dict[str, pd.DataFrame] = {}


# ─── Pydantic models ───────────────────────────────────────────────────────────

class ConnectRequest(BaseModel):
    db_type: str
    host: str
    port: int
    database: str
    username: str
    password: str
    session_id: str = "default"


class QueryRequest(BaseModel):
    nl_query: str
    session_id: str = "default"
    max_rows: int = 1000


class FeedbackRequest(BaseModel):
    query_id: int
    feedback: int  # 1 = good, -1 = bad


class SaveReportRequest(BaseModel):
    name: str
    nl_query: str
    sql_query: str
    chart_type: str = "table"
    session_id: str = "default"


# ─── Helpers ───────────────────────────────────────────────────────────────────

def _get_session(session_id: str) -> Dict:
    if session_id not in _active_sessions:
        raise HTTPException(status_code=400, detail="No active database connection. Call /connect-db first.")
    return _active_sessions[session_id]


def _db_fingerprint(cfg: DBConfig) -> str:
    key = f"{cfg.db_type}{cfg.host}{cfg.port}{cfg.database}{cfg.username}"
    return hashlib.sha256(key.encode()).hexdigest()


# ─── Lifespan (startup) ────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up AI Reporting Engine...")
    # Attempt to pull model in background — non-blocking
    try:
        await nl_to_sql.pull_model_if_needed()
    except Exception as exc:
        logger.warning("Could not pull Ollama model on startup: %s", exc)
    yield
    DBConnector.close_all()
    logger.info("Shutdown complete.")


# ─── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="AI Reporting Engine",
    description="Self-hosted NL→SQL reporting engine with open-source LLMs.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    llm_status = await _router.status()
    return {
        "status": "ok",
        "llm_server": "connected" if llm_status["available"] else "unavailable",
        "model": llm_status["active"] or "none",
        "active_sessions": len(_active_sessions),
    }


@app.get("/llm-status")
async def llm_status():
    """Detailed health and selection status for all registered LLM providers."""
    return await _router.force_probe()


@app.post("/connect-db")
async def connect_db(req: ConnectRequest):
    """Connect to a database, extract schema, and index it into the vector store."""
    cfg = DBConfig(
        db_type=req.db_type,
        host=req.host,
        port=req.port,
        database=req.database,
        username=req.username,
        password=req.password,
    )

    try:
        engine = DBConnector.get_engine(cfg)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Connection failed: {exc}")

    # Extract and index schema
    extractor = SchemaExtractor(engine)
    try:
        schema = extractor.extract()
        chunks = extractor.get_schema_chunks()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Schema extraction failed: {exc}")

    fp = _db_fingerprint(cfg)
    vector_store.index_schema(fp, chunks)

    _active_sessions[req.session_id] = {
        "cfg": cfg,
        "engine": engine,
        "schema": schema,
        "fingerprint": fp,
        "db_type": req.db_type,
    }

    return {
        "status": "connected",
        "session_id": req.session_id,
        "db_type": req.db_type,
        "database": req.database,
        "tables": list(schema["tables"].keys()),
        "table_count": len(schema["tables"]),
        "relationship_count": len(schema["relationships"]),
    }


@app.get("/schema")
async def get_schema(session_id: str = Query(default="default")):
    """Return full schema for the connected database."""
    session = _get_session(session_id)
    schema = session["schema"]
    return {
        "tables": {
            name: {
                "columns": info["columns"],
                "primary_keys": info["primary_keys"],
                "row_count": info["row_count"],
            }
            for name, info in schema["tables"].items()
        },
        "relationships": schema["relationships"],
    }


@app.post("/query")
async def run_query(req: QueryRequest):
    """
    Full NL → SQL → Execute pipeline.
    Returns rows, column names, chart-ready format, and the generated SQL.
    """
    session = _get_session(req.session_id)
    schema = session["schema"]
    engine = session["engine"]
    fp = session["fingerprint"]
    db_type = session["db_type"]

    # 1. Retrieve relevant schema chunks via vector search
    schema_chunks = vector_store.search(fp, req.nl_query, top_k=6)

    # 2. Get few-shot examples from history
    few_shots = query_history.get_similar_queries(req.nl_query, limit=3)

    # 3. Build prompt
    prompt = build_nl_to_sql_prompt(req.nl_query, schema_chunks, few_shots, db_type)
    logger.info("Running NL→SQL for: %s", req.nl_query)

    # 4. LLM inference
    try:
        sql = await nl_to_sql.generate(prompt)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"LLM inference failed: {exc}")

    if not sql:
        raise HTTPException(status_code=422, detail="LLM returned empty SQL")

    # 5. Validate SQL
    validator = QueryValidator(schema)
    is_valid, err = validator.validate(sql)
    if not is_valid:
        query_history.log_query(req.nl_query, sql, fp, success=False, error_msg=err)
        raise HTTPException(status_code=422, detail=f"SQL validation failed: {err}")

    clean_sql = validator.sanitize(sql)

    # 6. Execute
    try:
        with engine.connect() as conn:
            result = conn.execute(text(clean_sql))
            columns = list(result.keys())
            rows = result.fetchmany(req.max_rows)
    except Exception as exc:
        query_history.log_query(req.nl_query, sql, fp, success=False, error_msg=str(exc))
        raise HTTPException(status_code=400, detail=f"Query execution failed: {exc}")

    df = pd.DataFrame(rows, columns=columns)

    # Store for export
    _last_results[req.session_id] = df

    # Serialize — convert non-JSON-serializable types
    records = json.loads(df.to_json(orient="records", date_format="iso"))

    query_id = query_history.log_query(
        req.nl_query, sql, fp, success=True, row_count=len(records)
    )

    return {
        "query_id": query_id,
        "nl_query": req.nl_query,
        "sql": sql,
        "columns": columns,
        "rows": records,
        "row_count": len(records),
        "chart_data": _to_chart_format(df, columns),
    }


@app.get("/recommendations")
async def get_recommendations(session_id: str = Query(default="default")):
    """Return AI-powered report recommendations based on schema + query history."""
    session = _get_session(session_id)
    schema = session["schema"]
    popular = query_history.get_popular_queries(limit=5)
    recs = recommendation_engine.recommend(schema, popular, top_k=8)
    return {"recommendations": recs}


@app.post("/feedback")
async def submit_feedback(req: FeedbackRequest):
    """Record user feedback (thumbs up/down) on a query result."""
    if req.feedback not in (-1, 1):
        raise HTTPException(status_code=400, detail="feedback must be 1 (good) or -1 (bad)")
    query_history.update_feedback(req.query_id, req.feedback)
    return {"status": "recorded"}


@app.post("/save-report")
async def save_report(req: SaveReportRequest):
    """Persist a named report for quick access later."""
    report_id = query_history.save_report(
        req.name, req.nl_query, req.sql_query, req.chart_type
    )
    return {"status": "saved", "report_id": report_id}


@app.get("/saved-reports")
async def list_saved_reports():
    return {"reports": query_history.list_saved_reports()}


@app.get("/export/{fmt}")
async def export_results(fmt: str, session_id: str = Query(default="default")):
    """Export last query result as CSV or Excel."""
    if fmt not in ("csv", "excel"):
        raise HTTPException(status_code=400, detail="fmt must be 'csv' or 'excel'")
    if session_id not in _last_results:
        raise HTTPException(status_code=404, detail="No query result to export")

    df = _last_results[session_id]

    if fmt == "csv":
        content = df.to_csv(index=False)
        return StreamingResponse(
            io.StringIO(content),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=report.csv"},
        )
    else:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Report")
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=report.xlsx"},
        )


# ─── Helper ────────────────────────────────────────────────────────────────────

def _to_chart_format(df: pd.DataFrame, columns: List[str]) -> Dict:
    """
    Return chart-ready payload.
    Heuristic: first text column = labels, numeric columns = datasets.
    """
    if df.empty or len(columns) < 2:
        return {}

    label_col = columns[0]
    numeric_cols = [c for c in columns[1:] if pd.api.types.is_numeric_dtype(df[c])]

    if not numeric_cols:
        return {}

    labels = df[label_col].astype(str).tolist()
    datasets = [
        {
            "label": col,
            "data": df[col].fillna(0).tolist(),
        }
        for col in numeric_cols
    ]

    return {"labels": labels, "datasets": datasets}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
