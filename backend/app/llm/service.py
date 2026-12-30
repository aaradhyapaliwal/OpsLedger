"""LLM service interface.

The agent's decisions (eligibility, amounts, approval, tool calls) are deterministic
and run OUTSIDE the LLM. This service is only used to phrase a natural-language reply
from structured facts. If no provider is configured (or it fails), we return None and
the agent uses its deterministic template reply — so the app works with NO API KEY.
"""
from __future__ import annotations
from typing import Optional
import httpx
import logging

from app.config import get_settings

logger = logging.getLogger("opsledger.llm")


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def provider(self) -> str:
        return self.settings.llm_provider.lower()

    @property
    def enabled(self) -> bool:
        if self.provider == "gemini":
            return bool(self.settings.gemini_api_key)
        if self.provider == "ollama":
            return True
        return False

    def generate(self, system: str, user: str, timeout: float = 20.0) -> Optional[str]:
        """Return a natural-language reply, or None to fall back to templates."""
        if not self.enabled:
            return None
        try:
            if self.provider == "gemini":
                return self._gemini(system, user, timeout)
            if self.provider == "ollama":
                return self._ollama(system, user, timeout)
        except Exception as e:  # never let LLM failure break the app
            logger.warning("LLM provider failed (%s): %s", self.provider, e)
            return None
        return None

    def _gemini(self, system: str, user: str, timeout: float) -> Optional[str]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        body = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
        }
        r = httpx.post(url, json=body, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _ollama(self, system: str, user: str, timeout: float) -> Optional[str]:
        url = f"{self.settings.ollama_base_url}/api/chat"
        body = {
            "model": self.settings.ollama_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
        }
        r = httpx.post(url, json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()["message"]["content"]


LLM = LLMService()
