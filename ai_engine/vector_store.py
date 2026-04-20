"""
ChromaDB-backed vector store for schema chunks.
Supports per-database collections so schemas never cross-contaminate.
"""

from __future__ import annotations
import hashlib
import logging
from typing import List, Dict, Any
import chromadb
from chromadb.config import Settings
from embeddings import EmbeddingService

logger = logging.getLogger(__name__)


class VectorStore:
    def __init__(self, persist_dir: str = "./chroma_db"):
        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False),
        )
        self.embedding_service = EmbeddingService()

    def _collection_name(self, db_fingerprint: str) -> str:
        # ChromaDB collection names must be 3-63 chars, alphanumeric/hyphen
        return "schema-" + db_fingerprint[:32]

    def index_schema(self, db_fingerprint: str, chunks: List[Dict[str, str]]) -> None:
        """
        Index schema chunks for a specific database.
        Each chunk: {"id": table_name, "text": "...", "table": table_name}
        Recreates collection to always reflect latest schema.
        """
        col_name = self._collection_name(db_fingerprint)

        # Drop and recreate to keep schema fresh
        try:
            self.client.delete_collection(col_name)
        except Exception:
            pass

        collection = self.client.create_collection(
            name=col_name,
            metadata={"hnsw:space": "cosine"},
        )

        if not chunks:
            return

        texts = [c["text"] for c in chunks]
        ids = [c["id"] for c in chunks]
        metadatas = [{"table": c["table"]} for c in chunks]
        embeddings = self.embedding_service.embed_batch(texts).tolist()

        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )
        logger.info("Indexed %d schema chunks for db: %s", len(chunks), db_fingerprint[:8])

    def search(self, db_fingerprint: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Return top-k most relevant schema chunks for a natural language query."""
        col_name = self._collection_name(db_fingerprint)

        try:
            collection = self.client.get_collection(col_name)
        except Exception:
            logger.warning("No schema indexed for db: %s", db_fingerprint[:8])
            return []

        query_embedding = self.embedding_service.embed(query).tolist()
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        output = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            output.append({
                "text": doc,
                "table": meta.get("table", ""),
                "score": 1 - dist,  # convert distance to similarity
            })

        return output

    def is_indexed(self, db_fingerprint: str) -> bool:
        col_name = self._collection_name(db_fingerprint)
        try:
            col = self.client.get_collection(col_name)
            return col.count() > 0
        except Exception:
            return False
