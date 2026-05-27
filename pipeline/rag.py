"""
pipeline/rag.py — RAG pipeline coordinator.

Connects the vector store retrieval to the extraction step.
Decides whether to use RAG based on similarity scores and config.
"""
from __future__ import annotations

from typing import Optional

from loguru import logger

from config import settings
from pipeline.models import RetrievedContext, TranscriptionResult


def get_rag_context(
    transcript: TranscriptionResult,
    project_name: Optional[str] = None,
    force_rag: bool = False,
) -> RetrievedContext:
    """
    Retrieve relevant context from past meetings for the current transcript.

    Args:
        transcript:   Current meeting transcript
        project_name: Optional project filter for retrieval
        force_rag:    Override the rag_enabled setting

    Returns:
        RetrievedContext — may have was_used=False if disabled or no relevant docs
    """
    if not settings.rag_enabled and not force_rag:
        logger.info("[RAG] RAG is disabled in settings")
        return RetrievedContext(was_used=False)

    from vector_store.chroma_store import get_store
    store = get_store()

    if store.total_chunks == 0:
        logger.info("[RAG] Knowledge base is empty — skipping retrieval")
        return RetrievedContext(was_used=False)

    return store.retrieve_for_meeting(transcript, project_name=project_name)
