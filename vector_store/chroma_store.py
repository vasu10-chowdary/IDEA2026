"""
vector_store/chroma_store.py — ChromaDB vector store wrapper.

Handles:
  - Chunking transcripts into speaker-turn segments
  - Embedding via OpenAI text-embedding-3-small (or local sentence-transformers)
  - Upsert to persistent ChromaDB collection
  - Semantic retrieval with similarity threshold filtering
  - Metadata filtering by project, date, meeting_id
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional
from uuid import uuid4

from loguru import logger

from config import settings
from pipeline.models import (
    DocumentChunk,
    MeetingMinutes,
    RetrievedContext,
    SpeakerTurn,
    TranscriptionResult,
)


# ── Chunking Strategy ─────────────────────────────────────────────────────────

def chunk_transcript(
    transcript: TranscriptionResult,
    meeting_id: str,
    window_seconds: float = 60.0,
    overlap_seconds: float = 10.0,
) -> list[DocumentChunk]:
    """
    Chunk a transcript into overlapping time-window segments.

    Strategy:
      - If diarization exists → chunk by speaker turn, merging short turns
      - If no diarization → chunk by time windows with overlap
      - Preserve speaker metadata at chunk level

    Args:
        transcript:       TranscriptionResult with speaker turns
        meeting_id:       ID of the meeting (for metadata)
        window_seconds:   Target window size in seconds
        overlap_seconds:  Overlap between adjacent chunks

    Returns:
        List of DocumentChunk objects ready for embedding
    """
    chunks: list[DocumentChunk] = []

    if transcript.has_diarization and transcript.speaker_turns:
        # ── Diarized chunking ─────────────────────────────────────────────────
        # Merge consecutive turns from same speaker, then split on window_seconds
        merged: list[SpeakerTurn] = []
        current = transcript.speaker_turns[0]

        for turn in transcript.speaker_turns[1:]:
            same_speaker = turn.speaker == current.speaker
            within_window = (
                current.start_time is not None
                and turn.end_time is not None
                and (turn.end_time - current.start_time) < window_seconds
            )
            if same_speaker and within_window:
                current = SpeakerTurn(
                    speaker=current.speaker,
                    text=current.text + " " + turn.text,
                    start_time=current.start_time,
                    end_time=turn.end_time,
                    confidence=min(
                        c for c in [current.confidence, turn.confidence] if c is not None
                    ) if current.confidence and turn.confidence else None,
                )
            else:
                merged.append(current)
                current = turn
        merged.append(current)

        for turn in merged:
            if len(turn.text.strip()) < 10:
                continue  # skip tiny fragments
            chunks.append(
                DocumentChunk(
                    chunk_id=str(uuid4()),
                    meeting_id=meeting_id,
                    speaker=turn.speaker,
                    text=f"[{turn.speaker}] {turn.text}",
                    start_time=turn.start_time,
                    end_time=turn.end_time,
                    chunk_type="transcript",
                    metadata={
                        "meeting_id": meeting_id,
                        "speaker": turn.speaker,
                        "start_time": turn.start_time,
                        "end_time": turn.end_time,
                        "audio_file": transcript.audio_file_name,
                        "language": transcript.language,
                    },
                )
            )
    else:
        # ── Undiarized chunking by word/token count ───────────────────────────
        words = transcript.raw_text.split()
        # Approximate: 150 words ≈ 60 seconds of speech
        chunk_size = int(window_seconds * 2.5)
        step_size = int((window_seconds - overlap_seconds) * 2.5)

        for i in range(0, max(1, len(words) - chunk_size + step_size), step_size):
            chunk_words = words[i: i + chunk_size]
            if len(chunk_words) < 5:
                continue
            chunks.append(
                DocumentChunk(
                    chunk_id=str(uuid4()),
                    meeting_id=meeting_id,
                    text=" ".join(chunk_words),
                    chunk_type="transcript",
                    metadata={
                        "meeting_id": meeting_id,
                        "audio_file": transcript.audio_file_name,
                        "language": transcript.language,
                    },
                )
            )

    logger.info(f"[Chunker] Created {len(chunks)} chunks for meeting {meeting_id}")
    return chunks


def chunk_minutes(minutes: MeetingMinutes) -> list[DocumentChunk]:
    """
    Create additional chunks from extracted minutes (summary, action items, decisions).
    These provide high-signal context for future RAG queries.
    """
    chunks: list[DocumentChunk] = []
    base_meta = {
        "meeting_id": minutes.meeting_id,
        "date": minutes.date,
        "title": minutes.title,
    }

    # Summary chunk
    if minutes.executive_summary:
        chunks.append(DocumentChunk(
            meeting_id=minutes.meeting_id,
            text=f"Meeting Summary ({minutes.date}): {minutes.executive_summary}",
            chunk_type="summary",
            metadata={**base_meta, "chunk_subtype": "executive_summary"},
        ))

    # Action items chunk
    if minutes.action_items:
        ai_text = "\n".join(
            f"- {ai.description} (Owner: {ai.owner or 'TBD'}, "
            f"Due: {ai.deadline or 'TBD'}, Priority: {ai.priority.value})"
            for ai in minutes.action_items
        )
        chunks.append(DocumentChunk(
            meeting_id=minutes.meeting_id,
            text=f"Action Items from {minutes.date} {minutes.title}:\n{ai_text}",
            chunk_type="action_item",
            metadata={**base_meta, "chunk_subtype": "action_items"},
        ))

    # Decisions chunk
    if minutes.decisions:
        dec_text = "\n".join(f"- {d.description}" for d in minutes.decisions)
        chunks.append(DocumentChunk(
            meeting_id=minutes.meeting_id,
            text=f"Decisions from {minutes.date} {minutes.title}:\n{dec_text}",
            chunk_type="summary",
            metadata={**base_meta, "chunk_subtype": "decisions"},
        ))

    return chunks


# ── ChromaDB Store ────────────────────────────────────────────────────────────

class ChromaStore:
    """
    Persistent ChromaDB vector store for meeting documents.
    Uses OpenAI embeddings by default; falls back to local sentence-transformers.
    """

    def __init__(self) -> None:
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        self.client = chromadb.PersistentClient(
            path=str(settings.chroma_persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )

        self.embedding_fn = self._build_embedding_function()
        self.collection = self.client.get_or_create_collection(
            name=settings.chroma_collection_name,
            embedding_function=self.embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            f"[ChromaStore] Loaded collection '{settings.chroma_collection_name}' "
            f"({self.collection.count()} documents)"
        )

    def _build_embedding_function(self):
        """Build the embedding function based on config."""
        if settings.embedding_provider == "openai":
            from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
            return OpenAIEmbeddingFunction(
                api_key=settings.openai_api_key,
                model_name=settings.embedding_model,
            )
        else:
            from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
            return SentenceTransformerEmbeddingFunction(
                model_name="all-MiniLM-L6-v2"
            )

    # ── Write ──────────────────────────────────────────────────────────────────

    def upsert_chunks(self, chunks: list[DocumentChunk]) -> None:
        """Embed and store document chunks in the vector store."""
        if not chunks:
            return

        ids = [c.chunk_id for c in chunks]
        documents = [c.text for c in chunks]
        metadatas = [c.metadata for c in chunks]

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )
        logger.info(f"[ChromaStore] Upserted {len(chunks)} chunks")

    def index_meeting(
        self,
        transcript: TranscriptionResult,
        minutes: MeetingMinutes,
    ) -> None:
        """
        Full indexing pipeline for a completed meeting:
        1. Chunk the transcript
        2. Chunk the extracted minutes (summary/decisions/action items)
        3. Embed and upsert all chunks

        Also adds the meeting date to metadata for temporal filtering.
        """
        logger.info(f"[ChromaStore] Indexing meeting: {minutes.meeting_id}")

        transcript_chunks = chunk_transcript(transcript, minutes.meeting_id)
        # Add date to all transcript chunk metadata
        for ch in transcript_chunks:
            ch.metadata["date"] = minutes.date
            ch.metadata["title"] = minutes.title

        minutes_chunks = chunk_minutes(minutes)

        all_chunks = transcript_chunks + minutes_chunks
        self.upsert_chunks(all_chunks)
        logger.info(
            f"[ChromaStore] Indexed {len(all_chunks)} chunks for '{minutes.title}'"
        )

    # ── Read ───────────────────────────────────────────────────────────────────

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        where: Optional[dict] = None,
        similarity_threshold: Optional[float] = None,
    ) -> RetrievedContext:
        """
        Retrieve the most relevant document chunks for a query.

        Args:
            query:                Semantic search query
            top_k:                Max results (defaults to settings.rag_top_k)
            where:                ChromaDB metadata filter dict
            similarity_threshold: Min similarity score; below this, chunks are excluded

        Returns:
            RetrievedContext with chunks and scores
        """
        k = top_k or settings.rag_top_k
        threshold = similarity_threshold or settings.rag_similarity_threshold

        if self.collection.count() == 0:
            logger.info("[ChromaStore] Collection is empty — no context retrieved")
            return RetrievedContext(query=query, was_used=False)

        kwargs = {"query_texts": [query], "n_results": min(k, self.collection.count())}
        if where:
            kwargs["where"] = where

        results = self.collection.query(**kwargs)

        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        # ChromaDB cosine distance = 1 - similarity → convert back
        similarities = [1.0 - d for d in distances]

        # Filter by threshold
        filtered_chunks: list[DocumentChunk] = []
        filtered_scores: list[float] = []

        for doc, meta, sim in zip(documents, metadatas, similarities):
            if sim >= threshold:
                filtered_chunks.append(
                    DocumentChunk(
                        meeting_id=meta.get("meeting_id", ""),
                        text=doc,
                        metadata=meta,
                    )
                )
                filtered_scores.append(sim)

        was_used = len(filtered_chunks) > 0
        if was_used:
            logger.info(
                f"[ChromaStore] Retrieved {len(filtered_chunks)} chunks "
                f"(threshold={threshold}, max_score={max(filtered_scores):.3f})"
            )
        else:
            logger.info(
                f"[ChromaStore] No chunks above threshold {threshold} — skipping RAG"
            )

        return RetrievedContext(
            chunks=filtered_chunks,
            similarity_scores=filtered_scores,
            query=query,
            was_used=was_used,
        )

    def retrieve_for_meeting(
        self,
        transcript: TranscriptionResult,
        project_name: Optional[str] = None,
    ) -> RetrievedContext:
        """
        Build a composite query from the transcript and retrieve relevant context.
        This is the main RAG entry point during processing.
        """
        # Build a focused query from the first few speaker turns
        if transcript.has_diarization:
            sample = " ".join(
                t.text for t in transcript.speaker_turns[:10]
            )
        else:
            sample = transcript.raw_text[:1500]

        query = f"Meeting context: {sample}"
        if project_name:
            query = f"Project: {project_name}. {query}"

        where_filter = None
        if project_name:
            where_filter = {"title": {"$contains": project_name}}

        return self.retrieve(query=query, where=where_filter)

    def list_meetings(self) -> list[dict]:
        """Return a list of all indexed meetings (distinct by meeting_id)."""
        if self.collection.count() == 0:
            return []

        results = self.collection.get(
            where={"chunk_subtype": {"$eq": "executive_summary"}},
            include=["metadatas"],
        )
        meetings = []
        for meta in (results.get("metadatas") or []):
            meetings.append({
                "meeting_id": meta.get("meeting_id", ""),
                "title": meta.get("title", "Unknown"),
                "date": meta.get("date", ""),
            })
        return sorted(meetings, key=lambda x: x.get("date", ""), reverse=True)

    def delete_meeting(self, meeting_id: str) -> None:
        """Remove all chunks associated with a meeting."""
        self.collection.delete(where={"meeting_id": {"$eq": meeting_id}})
        logger.info(f"[ChromaStore] Deleted meeting {meeting_id}")

    @property
    def total_chunks(self) -> int:
        return self.collection.count()


# ── Singleton ─────────────────────────────────────────────────────────────────

_store: Optional[ChromaStore] = None


def get_store() -> ChromaStore:
    """Lazy singleton for the vector store."""
    global _store
    if _store is None:
        _store = ChromaStore()
    return _store
