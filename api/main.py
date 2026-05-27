"""
api/main.py — FastAPI backend for the Meeting Minutes Generation System.

Endpoints:
  POST /api/meetings/process    — Upload audio, run full pipeline, return minutes
  GET  /api/meetings/           — List all indexed meetings
  GET  /api/meetings/{id}       — Get minutes for a specific meeting
  DELETE /api/meetings/{id}     — Remove a meeting from the index
  GET  /api/health              — Health check
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from config import settings
from pipeline.extraction import extract_minutes
from pipeline.models import MeetingMinutes, ProcessingResponse, TranscriptionResult
from pipeline.rag import get_rag_context
from pipeline.transcription import transcribe_audio
from utils.audio_utils import (
    cleanup_temp_file,
    save_uploaded_file,
    validate_audio_file,
)
from vector_store.chroma_store import get_store


# ── App Initialization ────────────────────────────────────────────────────────

app = FastAPI(
    title="Meeting Minutes AI",
    description="AI-powered meeting minutes generation with RAG",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health Check ──────────────────────────────────────────────────────────────

@app.get("/api/health", tags=["System"])
async def health_check():
    """Returns system status and configuration summary."""
    store = get_store()
    return {
        "status": "healthy",
        "transcription_provider": settings.transcription_provider,
        "llm_model": settings.llm_model,
        "rag_enabled": settings.rag_enabled,
        "indexed_chunks": store.total_chunks,
        "embedding_provider": settings.embedding_provider,
    }


# ── Meeting Processing ────────────────────────────────────────────────────────

@app.post(
    "/api/meetings/process",
    response_model=ProcessingResponse,
    tags=["Meetings"],
    summary="Process a meeting audio file",
)
async def process_meeting(
    audio_file: UploadFile = File(..., description="Audio file (mp3/mp4/wav/m4a)"),
    meeting_title: Optional[str] = Form(None),
    meeting_date: Optional[str] = Form(None),
    participants: Optional[str] = Form(None, description="Comma-separated names"),
    project_name: Optional[str] = Form(None),
    additional_context: Optional[str] = Form(None),
    speakers_expected: Optional[int] = Form(None),
    index_after_processing: bool = Form(True, description="Add to knowledge base"),
):
    """
    Full pipeline:
    1. Save uploaded audio
    2. Transcribe (with diarization if available)
    3. Retrieve RAG context from past meetings
    4. Extract structured minutes via LLM
    5. Optionally index for future RAG
    """
    start_time = time.time()
    tmp_path: Optional[Path] = None

    try:
        # ── Save uploaded file ────────────────────────────────────────────────
        file_bytes = await audio_file.read()
        tmp_path = save_uploaded_file(file_bytes, audio_file.filename or "audio.mp3")
        validate_audio_file(tmp_path)

        # ── Parse participants ────────────────────────────────────────────────
        participant_list = (
            [p.strip() for p in participants.split(",") if p.strip()]
            if participants
            else None
        )

        # ── Transcription ─────────────────────────────────────────────────────
        logger.info(f"[API] Starting transcription for: {audio_file.filename}")
        transcript = transcribe_audio(
            tmp_path,
            speakers_expected=speakers_expected,
            language="en",
        )

        # ── RAG Context Retrieval ─────────────────────────────────────────────
        logger.info("[API] Retrieving RAG context...")
        rag_context = get_rag_context(transcript, project_name=project_name)

        # ── LLM Extraction ────────────────────────────────────────────────────
        logger.info("[API] Running LLM extraction...")
        minutes = extract_minutes(
            transcript,
            rag_context=rag_context,
            meeting_title=meeting_title,
            meeting_date=meeting_date,
            participants=participant_list,
            project_name=project_name,
            additional_context=additional_context,
        )

        # ── Index for future RAG ──────────────────────────────────────────────
        if index_after_processing:
            logger.info("[API] Indexing meeting in vector store...")
            store = get_store()
            store.index_meeting(transcript, minutes)

        elapsed = time.time() - start_time
        logger.info(f"[API] Processing complete in {elapsed:.1f}s")

        return ProcessingResponse(
            success=True,
            meeting_id=minutes.meeting_id,
            minutes=minutes,
            transcript=transcript,
            processing_time_seconds=round(elapsed, 2),
        )

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.exception(f"[API] Processing failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Processing failed: {str(e)}",
        )
    finally:
        if tmp_path:
            cleanup_temp_file(tmp_path)


# ── Knowledge Base Management ─────────────────────────────────────────────────

@app.get("/api/meetings/", tags=["Knowledge Base"], summary="List all indexed meetings")
async def list_meetings():
    """Return a list of all meetings stored in the knowledge base."""
    store = get_store()
    meetings = store.list_meetings()
    return {"meetings": meetings, "total": len(meetings)}


@app.delete(
    "/api/meetings/{meeting_id}",
    tags=["Knowledge Base"],
    summary="Remove a meeting from the knowledge base",
)
async def delete_meeting(meeting_id: str):
    """Delete all chunks associated with a meeting ID."""
    store = get_store()
    store.delete_meeting(meeting_id)
    return {"success": True, "deleted_meeting_id": meeting_id}


# ── Dev entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.app_env == "development",
        log_level=settings.app_log_level.lower(),
    )
