"""
LLM provider abstraction layer.
Each class wraps one inference backend behind a common interface.
Add a new provider by subclassing BaseLLMProvider and registering
it in llm_router.py — no other files need to change.
"""

from __future__ import annotations
import logging
from abc import ABC, abstractmethod

import httpx

logger = logging.getLogger(__name__)


class BaseLLMProvider(ABC):
    """Common interface every LLM backend must satisfy."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable identifier shown in the UI and logs."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 512,
    ) -> str:
        """Return the raw model output for the given prompt string."""

    @abstractmethod
    async def is_healthy(self) -> bool:
        """Return True if the backend is reachable and the model is loaded."""


# ─── Provider implementations ─────────────────────────────────────────────────


class LlamaCppProvider(BaseLLMProvider):
    """
    llama-cpp-python HTTP server (or any OpenAI-compatible /v1/chat/completions).
    Works with: ghcr.io/abetlen/llama-cpp-python, llama.cpp full-cpu, LocalAI, vLLM.
    """

    def __init__(self, base_url: str, model: str = "local", timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    @property
    def name(self) -> str:
        return f"llama-cpp · {self.model}"

    async def generate(self, prompt: str, temperature: float = 0.1, max_tokens: int = 512) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stop": ["\n\n", "Question:", "###", "<|end|>", "<|endoftext|>"],
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/v1/chat/completions", json=payload)
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()

    async def is_healthy(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                resp = await client.get(f"{self.base_url}/v1/models")
                return resp.status_code == 200
        except Exception as exc:
            logger.debug("LlamaCpp health check failed: %s", exc)
            return False


class OllamaProvider(BaseLLMProvider):
    """
    Ollama self-hosted LLM server.
    Uses Ollama's native /api/generate endpoint.
    """

    def __init__(self, base_url: str, model: str = "mistral", timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    @property
    def name(self) -> str:
        return f"ollama · {self.model}"

    async def generate(self, prompt: str, temperature: float = 0.1, max_tokens: int = 512) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "top_p": 0.9,
                "num_predict": max_tokens,
                "stop": ["\n\n", "Question:", "###"],
            },
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            return resp.json().get("response", "").strip()

    async def is_healthy(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                if resp.status_code != 200:
                    return False
                models = [m["name"] for m in resp.json().get("models", [])]
                return any(self.model in m for m in models)
        except Exception as exc:
            logger.debug("Ollama health check failed: %s", exc)
            return False


class OpenAICompatibleProvider(BaseLLMProvider):
    """
    Generic OpenAI-compatible REST API.
    Works with: Together AI, Groq, Mistral API, Anyscale, self-hosted vLLM, etc.
    Set EXTERNAL_LLM_API_KEY=none for unauthenticated local endpoints.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "none",
        timeout: int = 60,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    @property
    def name(self) -> str:
        return f"external · {self.model}"

    async def generate(self, prompt: str, temperature: float = 0.1, max_tokens: int = 512) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
                headers=headers,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()

    async def is_healthy(self) -> bool:
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            async with httpx.AsyncClient(timeout=8) as client:
                resp = await client.get(f"{self.base_url}/v1/models", headers=headers)
                return resp.status_code == 200
        except Exception as exc:
            logger.debug("External LLM health check failed: %s", exc)
            return False
