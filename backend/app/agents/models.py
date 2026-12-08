"""Fabrica del modelo de chat.

Permite cambiar de proveedor (Gemini u Ollama) sin tocar el resto del
codigo. El proveedor se elige con la variable `LLM_PROVIDER`.
"""
from __future__ import annotations

from langchain_core.language_models import BaseChatModel

from app.core.config import settings
from app.core.exceptions import ModelError
from app.core.logging import get_logger

logger = get_logger(__name__)


def get_chat_model() -> BaseChatModel:
    """Crea el modelo de chat configurado.

    Para Gemini se omite `temperature`: los modelos de la familia 3.5
    Flash-Lite usan valores de muestreo fijos y avisan por warning si se
    intenta cambiarlo.
    """
    provider = settings.llm_provider.lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        logger.info("Usando modelo local de Ollama: %s", settings.ollama_model)
        return ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=0.3,
        )

    if provider != "gemini":
        raise ModelError(
            f"Proveedor de IA no soportado: '{settings.llm_provider}'. "
            "Usa 'gemini' u 'ollama'.",
            "unsupported_provider",
        )

    if not settings.google_api_key:
        raise ModelError(
            "Falta la variable GOOGLE_API_KEY: el agente no puede funcionar sin ella.",
            "missing_api_key",
        )

    from langchain_google_genai import ChatGoogleGenerativeAI

    logger.info("Usando Gemini: %s", settings.llm_model)
    return ChatGoogleGenerativeAI(
        model=settings.llm_model,
        google_api_key=settings.google_api_key,
        max_output_tokens=2048,
    )


def get_embeddings():
    """Crea el modelo de embeddings configurado.

    `gemini-embedding-2` devuelve vectores ya normalizados con
    `output_dimensionality=768`, lo que permite usar la distancia coseno
    de pgvector sin transformaciones intermedias.
    """
    if settings.llm_provider.lower() == "ollama":
        from langchain_ollama import OllamaEmbeddings

        return OllamaEmbeddings(model="nomic-embed-text", base_url=settings.ollama_base_url)

    if not settings.google_api_key:
        raise ModelError(
            "Falta la variable GOOGLE_API_KEY: no se pueden generar embeddings sin ella.",
            "missing_api_key",
        )

    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    return GoogleGenerativeAIEmbeddings(
        model=settings.embedding_model,
        google_api_key=settings.google_api_key,
        output_dimensionality=settings.embedding_dimensions,
    )
