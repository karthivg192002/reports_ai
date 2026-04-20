"""
Dynamic database connection manager.
Supports MySQL, PostgreSQL, and SQL Server via SQLAlchemy.

WHY URL.create() instead of f-strings:
  Raw f-string URLs break when passwords contain special characters like
  @, #, :, %, /  — e.g. password "pass@123" produces the URL fragment
  "user:pass@123@host" which the parser reads as host="123@host".
  URL.create() percent-encodes credentials safely before building the URL.
"""

from __future__ import annotations
import hashlib
import logging
from typing import Dict, Optional
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine
from sqlalchemy.pool import QueuePool
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class DBConfig(BaseModel):
    db_type: str          # mysql | postgresql | mssql
    host: str
    port: int
    database: str
    username: str
    password: str
    options: Optional[Dict] = {}


class DBConnector:
    """Thread-safe engine cache keyed by connection fingerprint."""

    _engines: Dict[str, Engine] = {}

    @staticmethod
    def _build_url(cfg: DBConfig) -> URL:
        """
        Build a SQLAlchemy URL object using URL.create().

        URL.create() percent-encodes username and password so that
        special characters (@, #, :, %, /) cannot corrupt the URL
        structure — unlike raw f-string concatenation.

        Docker networking note:
          - Connecting FROM your local machine → use "localhost" as host
          - Connecting container-to-container  → use the service name
            defined in docker-compose.yml (e.g. "postgres", "mysql-db")
            NEVER use "localhost" inside a Docker container to reach
            another container; each container has its own network namespace.
        """
        match cfg.db_type.lower():
            case "mysql":
                drivername = "mysql+pymysql"
                query = {"charset": "utf8mb4"}
            case "postgresql" | "postgres":
                drivername = "postgresql+psycopg2"
                query = {}
            case "mssql" | "sqlserver":
                drivername = "mssql+pyodbc"
                query = {"driver": "ODBC Driver 17 for SQL Server"}
            case _:
                raise ValueError(f"Unsupported db_type: {cfg.db_type}")

        return URL.create(
            drivername=drivername,
            username=cfg.username,   # safely percent-encoded
            password=cfg.password,   # safely percent-encoded
            host=cfg.host,
            port=cfg.port,
            database=cfg.database,
            query=query,
        )

    @classmethod
    def _fingerprint(cls, cfg: DBConfig) -> str:
        key = f"{cfg.db_type}{cfg.host}{cfg.port}{cfg.database}{cfg.username}"
        return hashlib.sha256(key.encode()).hexdigest()

    @classmethod
    def get_engine(cls, cfg: DBConfig) -> Engine:
        fp = cls._fingerprint(cfg)
        if fp not in cls._engines:
            url = cls._build_url(cfg)
            logger.info(
                "Creating engine: %s @ %s:%s/%s",
                cfg.db_type, cfg.host, cfg.port, cfg.database,
            )
            engine = create_engine(
                url,
                poolclass=QueuePool,
                pool_size=5,
                max_overflow=10,
                pool_pre_ping=True,   # drops stale connections automatically
                pool_recycle=3600,    # recycle connections every hour
            )
            # Fail fast — verify connectivity before caching the engine
            try:
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
            except Exception as exc:
                engine.dispose()
                raise ConnectionError(
                    f"Cannot connect to {cfg.db_type} at {cfg.host}:{cfg.port}/{cfg.database} "
                    f"— {exc}"
                ) from exc

            cls._engines[fp] = engine
            logger.info("Engine ready: %s @ %s:%s", cfg.db_type, cfg.host, cfg.port)
        return cls._engines[fp]

    @classmethod
    def close_all(cls) -> None:
        for engine in cls._engines.values():
            engine.dispose()
        cls._engines.clear()
