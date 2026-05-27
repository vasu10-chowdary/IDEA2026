"""
config.py — Centralised application configuration via pydantic-settings.
All settings are read from environment variables / .env file.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── LLM ───────────────────────────────────────────────────────────────────
    openai_api_key: str = Field(default="", description="OpenAI API key")
    anthropic_api_key: str = Field(default="", description="Anthropic API key")
    groq_api_key: str = Field(default="", description="Groq API key")
    groq_ssl_verify: bool = Field(default=True, description="Whether to verify SSL for Groq API requests")

    llm_provider: Literal["openai", "anthropic", "groq"] = "groq"
    llm_model: str = "llama-3.3-70b-versatile"
    llm_temperature: float = 0.1

    # ── Transcription ─────────────────────────────────────────────────────────
    assemblyai_api_key: str = Field(default="", description="AssemblyAI API key")
    transcription_provider: Literal[
        "groq_whisper", "openai_whisper", "assemblyai", "local_whisper"
    ] = "groq_whisper"

    # ── Embeddings ────────────────────────────────────────────────────────────
    embedding_provider: Literal["openai", "local"] = "local"
    embedding_model: str = "all-MiniLM-L6-v2"

    # ── Vector Store ──────────────────────────────────────────────────────────
    chroma_persist_dir: Path = Path("./data/chroma_db")
    chroma_collection_name: str = "meeting_minutes"

    # ── RAG ───────────────────────────────────────────────────────────────────
    rag_enabled: bool = True
    rag_top_k: int = 5
    rag_similarity_threshold: float = 0.65

    # ── App ───────────────────────────────────────────────────────────────────
    app_env: Literal["development", "production"] = "development"
    app_log_level: str = "INFO"
    max_audio_size_mb: int = 500
    supported_languages: str = "en"

    # ── API Server ────────────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_cors_origins: str = "http://localhost:8501"

    @validator("chroma_persist_dir", pre=True)
    def ensure_dir_exists(cls, v: Path | str) -> Path:
        p = Path(v)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",")]

    @property
    def supported_languages_list(self) -> list[str]:
        return [lang.strip() for lang in self.supported_languages.split(",")]


# Singleton — import this everywhere
settings = Settings()
