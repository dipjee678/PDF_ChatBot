"""All settings live here and come from environment variables (or .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class Settings:
    pdf_path: str = _env("PDF_PATH", str(ROOT / "data" / "Machine_Learning_Essentials.pdf"))
    index_dir: Path = Path(_env("INDEX_DIR", str(ROOT / "data" / "index")))
    figures_file: Path = ROOT / "data" / "figure_descriptions.json"
    formulas_file: Path = ROOT / "data" / "formulas.json"

    llm_provider: str = _env("LLM_PROVIDER", "gemini").lower()      # gemini | groq
    gemini_api_key: str = _env("GEMINI_API_KEY")
    gemini_model: str = _env("GEMINI_MODEL", "gemini-3.5-flash-lite")
    groq_api_key: str = _env("GROQ_API_KEY")
    groq_model: str = _env("GROQ_MODEL", "llama-3.3-70b-versatile")
    llm_timeout: float = float(_env("LLM_TIMEOUT", "45"))
    # USD per 1M tokens, only used for the cost estimate shown per question.
    # Free tiers cost nothing, so the default is 0; set your plan's prices.
    price_in_per_m: float = float(_env("LLM_PRICE_IN_PER_M", "0"))
    price_out_per_m: float = float(_env("LLM_PRICE_OUT_PER_M", "0"))

    embed_model: str = _env("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
    top_k: int = int(_env("TOP_K", "6"))
    # Below this fused relevance we treat the question as "not in the book"
    # before even calling the LLM. Tuned on eval/questions.json.
    min_relevance: float = float(_env("MIN_RELEVANCE", "0.52"))

    max_question_chars: int = 1000


settings = Settings()
