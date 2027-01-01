"""
llm_factory.py

Builds LangChain chat models from `"provider:model_id"` strings (Groq / Gemini),
with graceful fallback using config-driven fallback model names from `app.config`.
"""

import logging
from typing import Tuple

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from app.config import settings

logger = logging.getLogger(__name__)


def _build_groq(model_name: str, temperature: float) -> BaseChatModel:
    return ChatGroq(
        model=model_name,
        api_key=settings.GROQ_API_KEY,
        temperature=temperature,
    )


def _build_gemini(model_name: str, temperature: float) -> BaseChatModel:
    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=temperature,
    )


def build_llm(model_spec: str, temperature: float = 0.2) -> Tuple[BaseChatModel, str]:
    """
    Instantiate a chat model from `'provider:model_name'` (e.g., `'groq:llama-3.3-70b-versatile'`).
    Returns `(llm_instance, resolved_model_spec)`.
    """
    if ":" in model_spec:
        provider, model_name = model_spec.split(":", 1)
        provider = provider.strip().lower()
        model_name = model_name.strip()
    else:
        provider, model_name = "gemini", model_spec.strip()

    has_groq = bool(settings.GROQ_API_KEY)
    has_gemini = bool(settings.GEMINI_API_KEY)

    if not has_groq and not has_gemini:
        raise RuntimeError(
            "No LLM API key found. Set GROQ_API_KEY and/or GEMINI_API_KEY in backend/.env."
        )

    if provider == "groq":
        if has_groq:
            return _build_groq(model_name, temperature), f"groq:{model_name}"
        logger.warning(
            "GROQ_API_KEY missing; falling back to Gemini (%s).",
            settings.FALLBACK_GEMINI_MODEL,
        )
        return (
            _build_gemini(settings.FALLBACK_GEMINI_MODEL, temperature),
            f"gemini:{settings.FALLBACK_GEMINI_MODEL}",
        )

    if provider == "gemini":
        if has_gemini:
            return _build_gemini(model_name, temperature), f"gemini:{model_name}"
        logger.warning(
            "GEMINI_API_KEY missing; falling back to Groq (%s).",
            settings.FALLBACK_GROQ_MODEL,
        )
        return (
            _build_groq(settings.FALLBACK_GROQ_MODEL, temperature),
            f"groq:{settings.FALLBACK_GROQ_MODEL}",
        )

    raise ValueError(f"Unsupported LLM provider '{provider}' in model spec '{model_spec}'.")
