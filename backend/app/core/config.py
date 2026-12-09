"""Configuración central del backend.

Todas las variables se leen del entorno (archivo .env en desarrollo,
variables de entorno del proveedor en producción). Ningún secreto se
escribe en el código.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Configuración de la aplicación, cargada desde el entorno."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Base de datos ---
    database_url: str
    database_url_pooled: str | None = None

    # --- Inteligencia artificial ---
    google_api_key: str | None = None
    llm_provider: str = "gemini"
    llm_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-2"
    embedding_dimensions: int = 768

    # --- Ollama (proveedor local de respaldo) ---
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:4b"

    # --- Seguridad ---
    secret_key: str
    access_token_expire_minutes: int = 1440

    # --- RAG ---
    rag_chunk_size: int = 1000
    rag_chunk_overlap: int = 200
    rag_top_k: int = 6
    rag_collection_name: str = "tourism"
    # Distancia coseno maxima para aceptar un fragmento. gemini-embedding-2
    # devuelve vectores normalizados, asi que la distancia esta en [0, 2];
    # 0.75 es permisivo pero descarta resultados de otro pais sin relacion.
    rag_max_distance: float = 0.75
    rag_embed_batch_size: int = 32

    # --- Servidor ---
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 10
    log_level: str = "INFO"

    # --- Aplicacion ---
    app_name: str = "GlobeGuide AI"
    api_prefix: str = "/api"
    debug: bool = False

    # --- Solo desarrollo ---
    # Vista previa del agente sin autenticacion. Desactivada por defecto:
    # un endpoint publico que consume cuota de IA no debe existir en
    # produccion. Se habilita unicamente en local.
    enable_agent_preview: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        """Origenes permitidos, separados por coma."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        """Tamano maximo de archivo en bytes."""
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Devuelve la configuracion cacheada (se lee una sola vez)."""
    return Settings()


settings = get_settings()
