"""Thin wrapper around the official google-genai SDK (Gemini).

Only ever instantiated server-side; the API key never reaches the browser.
"""
from __future__ import annotations

import json
import logging
from typing import TypeVar

from pydantic import BaseModel

log = logging.getLogger("justice_ai.gemini")
T = TypeVar("T", bound=BaseModel)


class GeminiError(RuntimeError):
    pass


class GeminiClient:
    def __init__(self, api_key: str, model: str, embed_model: str, embed_dim: int, timeout_s: int = 60):
        from google import genai

        self._genai = genai
        self.client = genai.Client(api_key=api_key, http_options={"timeout": timeout_s * 1000})
        self.model = model
        self.embed_model = embed_model
        self.embed_dim = embed_dim

    def generate_structured(self, system: str, prompt: str, schema: type[T], temperature: float = 0.2) -> T:
        from google.genai import types

        try:
            resp = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=temperature,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
        except Exception as exc:
            raise GeminiError(f"Gemini request failed: {type(exc).__name__}: {exc}") from exc
        parsed = getattr(resp, "parsed", None)
        if isinstance(parsed, schema):
            return parsed
        text = getattr(resp, "text", None) or ""
        try:
            return schema.model_validate(json.loads(text))
        except Exception as exc:
            raise GeminiError(f"Gemini returned output that does not match the schema: {exc}") from exc

    def embed(self, texts: list[str], task: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
        from google.genai import types

        try:
            resp = self.client.models.embed_content(
                model=self.embed_model,
                contents=texts,
                config=types.EmbedContentConfig(task_type=task, output_dimensionality=self.embed_dim),
            )
        except Exception as exc:
            raise GeminiError(f"Gemini embedding failed: {exc}") from exc
        return [list(e.values) for e in resp.embeddings]
