"""
NL → SQL generator.
Delegates LLM inference to the injected LLMRouter; handles only SQL-specific
output cleaning here so providers stay generic.
"""

from __future__ import annotations
import logging
import re

from llm_router import LLMRouter

logger = logging.getLogger(__name__)


class NLToSQL:
    def __init__(self, router: LLMRouter):
        self.router = router

    async def generate(self, prompt: str) -> str:
        raw = await self.router.generate(prompt)
        sql = self._clean_output(raw)
        logger.info("Generated SQL: %s", sql[:200])
        return sql

    def _clean_output(self, raw: str) -> str:
        """Strip markdown fences, comment lines, and enforce semicolon termination."""
        raw = re.sub(r"```(?:sql)?\s*", "", raw, flags=re.IGNORECASE)
        raw = raw.replace("```", "")

        lines = []
        for line in raw.splitlines():
            stripped = line.strip()
            if stripped.startswith("--"):
                continue
            lines.append(line)
            if stripped.endswith(";"):
                break

        sql = "\n".join(lines).strip()
        if sql and not sql.endswith(";"):
            sql += ";"
        return sql

    async def health_check(self) -> bool:
        status = await self.router.status()
        return status["available"]

    async def pull_model_if_needed(self) -> None:
        """Trigger a fresh provider probe on startup."""
        status = await self.router.force_probe()
        if not status["available"]:
            logger.warning(
                "No LLM providers healthy on startup. "
                "Inference will fail until at least one provider becomes reachable."
            )
        else:
            logger.info("Active LLM provider: %s", status["active"])
