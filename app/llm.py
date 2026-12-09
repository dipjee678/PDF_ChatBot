"""Thin wrappers around the LLM providers.

Both providers are asked for JSON only and run at temperature 0. Each call
returns the parsed JSON plus token counts and latency so the API can report
speed and cost per question.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass

import httpx

from app.config import settings


class LLMError(RuntimeError):
    """The model could not be reached or returned something unusable."""


@dataclass
class LLMReply:
    data: dict
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Cost of one call at the prices set in .env (0 on a free tier)."""
    return (input_tokens * settings.price_in_per_m + output_tokens * settings.price_out_per_m) / 1_000_000


def _parse_json(text: str) -> dict:
    text = (text or "").strip()
    # some models wrap JSON in ```json fences even when told not to
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise LLMError("model did not return JSON")
        try:
            data = json.loads(text[start:end + 1])
        except json.JSONDecodeError as exc:
            raise LLMError(f"model returned malformed JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise LLMError("model returned JSON that is not an object")
    return data


class GeminiLLM:
    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        from google import genai
        self._client = genai.Client(api_key=api_key, http_options={"timeout": int(settings.llm_timeout * 1000)})
        self.model = model

    def complete_json(self, system: str, user: str) -> LLMReply:
        from google.genai import types
        t0 = time.perf_counter()
        try:
            resp = self._client.models.generate_content(
                model=self.model,
                contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.0,
                    response_mime_type="application/json",
                ),
            )
        except Exception as exc:
            raise LLMError(f"Gemini request failed: {exc}") from exc
        usage = getattr(resp, "usage_metadata", None)
        return LLMReply(
            data=_parse_json(resp.text),
            model=self.model,
            input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
            output_tokens=(getattr(usage, "candidates_token_count", 0) or 0) + (getattr(usage, "thoughts_token_count", 0) or 0),
            seconds=time.perf_counter() - t0,
        )


class GroqLLM:
    URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise LLMError("GROQ_API_KEY is not set")
        self._key = api_key
        self.model = model

    def complete_json(self, system: str, user: str) -> LLMReply:
        t0 = time.perf_counter()
        try:
            r = httpx.post(
                self.URL,
                headers={"Authorization": f"Bearer {self._key}"},
                json={
                    "model": self.model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                },
                timeout=settings.llm_timeout,
            )
            r.raise_for_status()
            body = r.json()
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"Groq returned HTTP {exc.response.status_code}: {exc.response.text[:200]}") from exc
        except Exception as exc:
            raise LLMError(f"Groq request failed: {exc}") from exc
        usage = body.get("usage", {})
        return LLMReply(
            data=_parse_json(body["choices"][0]["message"]["content"]),
            model=self.model,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            seconds=time.perf_counter() - t0,
        )


def make_llm():
    if settings.llm_provider == "groq":
        return GroqLLM(settings.groq_api_key, settings.groq_model)
    if settings.llm_provider == "gemini":
        return GeminiLLM(settings.gemini_api_key, settings.gemini_model)
    raise LLMError(f"unknown LLM_PROVIDER '{settings.llm_provider}' (use gemini or groq)")
