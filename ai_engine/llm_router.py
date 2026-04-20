"""
LLM Router — auto-selects the best available provider with fallback.

Priority order is determined by the order providers are passed to __init__.
The router probes all providers in parallel every PROBE_INTERVAL seconds,
uses the first healthy one, and falls back to the next if inference fails.

Usage:
    router = LLMRouter([llama_cpp_provider, ollama_provider, external_provider])
    sql = await router.generate(prompt)
    status = await router.status()
"""

from __future__ import annotations
import asyncio
import logging
import os
import time
from typing import Optional

STARTUP_RETRY_ATTEMPTS = 6   # how many times to re-probe if nothing is healthy yet
STARTUP_RETRY_DELAY   = 15   # seconds between startup retries

from llm_provider import BaseLLMProvider, LlamaCppProvider, OllamaProvider, OpenAICompatibleProvider

logger = logging.getLogger(__name__)

PROBE_INTERVAL = 60  # seconds between background re-probes


class LLMRouter:
    def __init__(self, providers: list[BaseLLMProvider]):
        if not providers:
            raise ValueError("LLMRouter requires at least one provider.")
        self._providers = providers
        self._active: Optional[BaseLLMProvider] = None
        self._statuses: dict[str, bool] = {p.name: False for p in providers}
        self._last_probe: float = 0.0

    # ── Internal probe ────────────────────────────────────────────────────────

    async def _probe_once(self) -> None:
        """Run one round of health checks across all providers."""
        results = await asyncio.gather(
            *[p.is_healthy() for p in self._providers],
            return_exceptions=True,
        )
        prev_active = self._active
        self._active = None
        for provider, result in zip(self._providers, results):
            healthy = result is True
            self._statuses[provider.name] = healthy
            if healthy and self._active is None:
                self._active = provider
        self._last_probe = time.monotonic()
        if self._active != prev_active:
            logger.info(
                "LLM provider switched: %s → %s",
                prev_active.name if prev_active else "none",
                self._active.name if self._active else "none",
            )

    async def _probe(self, force: bool = False) -> None:
        now = time.monotonic()
        if not force and self._active and (now - self._last_probe) < PROBE_INTERVAL:
            return

        await self._probe_once()

        # If nothing is healthy yet (e.g. model still loading on startup),
        # retry a few times with short sleeps rather than caching a hard failure
        # for the full PROBE_INTERVAL.
        if not self._active:
            for attempt in range(1, STARTUP_RETRY_ATTEMPTS + 1):
                logger.info(
                    "No healthy LLM providers yet — retrying in %ds (attempt %d/%d)",
                    STARTUP_RETRY_DELAY, attempt, STARTUP_RETRY_ATTEMPTS,
                )
                await asyncio.sleep(STARTUP_RETRY_DELAY)
                await self._probe_once()
                if self._active:
                    break

    # ── Public API ────────────────────────────────────────────────────────────

    async def generate(self, prompt: str) -> str:
        """
        Generate text using the best available provider.
        Tries the active provider first, then falls back through the rest.
        Raises RuntimeError if all providers fail.
        """
        await self._probe()

        if not self._active:
            raise RuntimeError(
                "No LLM providers are healthy. "
                "Check that llm-server (or ollama) is running and the model is loaded."
            )

        # Build attempt order: active first, then the rest in priority order
        ordered = [self._active] + [p for p in self._providers if p is not self._active]

        last_exc: Exception = RuntimeError("Unknown error")
        for provider in ordered:
            try:
                text = await provider.generate(prompt)
                if provider is not self._active:
                    logger.info("Failover successful — now using: %s", provider.name)
                    self._active = provider
                    self._statuses[provider.name] = True
                return text
            except Exception as exc:
                logger.warning("Provider '%s' failed during generate: %s", provider.name, exc)
                self._statuses[provider.name] = False
                last_exc = exc

        raise RuntimeError(f"All LLM providers failed. Last error: {last_exc}")

    async def status(self) -> dict:
        """Return current health state of all providers."""
        await self._probe()
        return {
            "active": self._active.name if self._active else None,
            "available": self._active is not None,
            "providers": [
                {
                    "name": p.name,
                    "healthy": self._statuses.get(p.name, False),
                    "priority": i,
                    "is_active": p is self._active,
                }
                for i, p in enumerate(self._providers)
            ],
        }

    async def force_probe(self) -> dict:
        """Immediately re-probe all providers and return fresh status."""
        await self._probe(force=True)
        return await self.status()


# ─── Factory — builds router from environment variables ───────────────────────

def build_router_from_env() -> LLMRouter:
    """
    Reads env vars and returns a configured LLMRouter.
    Providers are registered in priority order:
      1. llama-cpp-python / OpenAI-compatible (LLM_BASE_URL)
      2. Ollama (OLLAMA_BASE_URL)
      3. External API (EXTERNAL_LLM_URL)

    Set any combination; the router uses whichever are healthy.
    """
    providers: list[BaseLLMProvider] = []

    # ── 1. llama-cpp-python or any OpenAI-compatible local server ────────────
    llm_url = os.getenv("LLM_BASE_URL", "").strip()
    llm_model = os.getenv("LLM_MODEL", "local").strip()
    if llm_url:
        providers.append(LlamaCppProvider(base_url=llm_url, model=llm_model))
        logger.info("Registered provider: LlamaCpp at %s (model: %s)", llm_url, llm_model)

    # ── 2. Ollama ─────────────────────────────────────────────────────────────
    ollama_url = os.getenv("OLLAMA_BASE_URL", "").strip()
    ollama_model = os.getenv("OLLAMA_MODEL", "mistral").strip()
    if ollama_url:
        providers.append(OllamaProvider(base_url=ollama_url, model=ollama_model))
        logger.info("Registered provider: Ollama at %s (model: %s)", ollama_url, ollama_model)

    # ── 3. External OpenAI-compatible API (Together AI, Groq, etc.) ──────────
    ext_url = os.getenv("EXTERNAL_LLM_URL", "").strip()
    ext_model = os.getenv("EXTERNAL_LLM_MODEL", "").strip()
    ext_key = os.getenv("EXTERNAL_LLM_API_KEY", "none").strip()
    if ext_url and ext_model:
        providers.append(OpenAICompatibleProvider(base_url=ext_url, model=ext_model, api_key=ext_key))
        logger.info("Registered provider: External API at %s (model: %s)", ext_url, ext_model)

    if not providers:
        raise RuntimeError(
            "No LLM providers configured. "
            "Set at least one of: LLM_BASE_URL, OLLAMA_BASE_URL, or EXTERNAL_LLM_URL."
        )

    return LLMRouter(providers)
