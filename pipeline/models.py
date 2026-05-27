"""
pipeline/models.py — All Pydantic data models for the meeting minutes pipeline.
These models enforce structured output from the LLM and serve as the
single source of truth for data shapes across the entire application.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ── Enums ─────────────────────────────────────────────────────────────────────

class Priority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class MeetingType(str, Enum):
    STANDUP = "standup"
    PLANNING = "planning"
    RETROSPECTIVE = "retrospective"
    REVIEW = "review"
    BRAINSTORM = "brainstorm"
    DECISION = "decision"
    OTHER = "other"


class TranscriptionStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Transcription Models ───────────────────────────────────────────────────────

class SpeakerTurn(BaseModel):
    """A single speaker segment from the transcription."""
    speaker: str = Field(description="Speaker label (e.g., 'Speaker A', 'John')")
    text: str = Field(description="What the speaker said")
    start_time: Optional[float] = Field(None, description="Start time in seconds")
    end_time: Optional[float] = Field(None, description="End time in seconds")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)

    @property
    def timestamp_label(self) -> str:
        if self.start_time is not None:
            mins = int(self.start_time // 60)
            secs = int(self.start_time % 60)
            return f"[{mins:02d}:{secs:02d}]"
        return ""


class TranscriptionResult(BaseModel):
    """Full transcription output from the transcription provider."""
    raw_text: str = Field(description="Full transcript as plain text")
    speaker_turns: list[SpeakerTurn] = Field(
        default_factory=list,
        description="Diarized segments by speaker"
    )
    language: str = Field(default="en", description="Detected language code")
    duration_seconds: Optional[float] = None
    provider: str = Field(description="Which provider produced this transcript")
    audio_file_name: str = ""

    @property
    def has_diarization(self) -> bool:
        return len(self.speaker_turns) > 0

    @property
    def speakers(self) -> list[str]:
        seen: set[str] = set()
        return [
            t.speaker for t in self.speaker_turns
            if t.speaker not in seen and not seen.add(t.speaker)  # type: ignore
        ]

    def to_formatted_transcript(self) -> str:
        """Return a clean, readable transcript string."""
        if self.has_diarization:
            lines = []
            for turn in self.speaker_turns:
                ts = turn.timestamp_label
                lines.append(f"**{turn.speaker}** {ts}: {turn.text}")
            return "\n\n".join(lines)
        return self.raw_text


# ── Extraction Models (LLM Output) ────────────────────────────────────────────

class ActionItem(BaseModel):
    """A single action item extracted from the meeting."""
    id: str = Field(default_factory=lambda: str(uuid4())[:8])
    description: str = Field(description="Clear description of what needs to be done")
    owner: Optional[str] = Field(None, description="Person responsible (from transcript)")
    deadline: Optional[str] = Field(None, description="Stated deadline or timeframe")
    priority: Priority = Field(default=Priority.MEDIUM)
    source_quote: Optional[str] = Field(
        None, description="Exact quote from transcript that supports this action item"
    )
    confidence: float = Field(
        default=0.8, ge=0.0, le=1.0,
        description="Confidence that this is a genuine action item"
    )


class Decision(BaseModel):
    """A key decision made during the meeting."""
    description: str = Field(description="What was decided")
    rationale: Optional[str] = Field(None, description="Why this decision was made")
    made_by: Optional[str] = Field(None, description="Who made or announced the decision")
    source_quote: Optional[str] = Field(None, description="Supporting quote from transcript")


class RiskOrBlocker(BaseModel):
    """A risk or blocker mentioned in the meeting."""
    description: str
    owner: Optional[str] = None
    severity: Priority = Priority.MEDIUM


class MeetingMinutes(BaseModel):
    """
    The complete structured output of the meeting minutes pipeline.
    This is what the LLM is instructed to produce.
    """
    # Metadata
    meeting_id: str = Field(default_factory=lambda: str(uuid4()))
    title: str = Field(description="Inferred meeting title based on content")
    meeting_type: MeetingType = Field(default=MeetingType.OTHER)
    date: str = Field(description="Meeting date if mentioned, else today's date")
    duration_minutes: Optional[int] = Field(None, description="Estimated meeting duration")
    participants: list[str] = Field(
        default_factory=list,
        description="List of participant names/roles identified in transcript"
    )

    # Core Content
    executive_summary: str = Field(
        description="2-3 sentence high-level summary of the meeting"
    )
    key_discussion_points: list[str] = Field(
        description="Main topics discussed, as a bullet list"
    )
    action_items: list[ActionItem] = Field(
        default_factory=list,
        description="All action items with owners and deadlines"
    )
    decisions: list[Decision] = Field(
        default_factory=list,
        description="Decisions made during the meeting"
    )
    risks_and_blockers: list[RiskOrBlocker] = Field(
        default_factory=list,
        description="Risks or blockers identified"
    )

    # Follow-up
    next_steps: list[str] = Field(
        default_factory=list,
        description="General next steps not tied to a specific person"
    )
    next_meeting: Optional[str] = Field(
        None, description="Next meeting date/time if mentioned"
    )
    open_questions: list[str] = Field(
        default_factory=list,
        description="Unresolved questions that need follow-up"
    )

    # Quality signals
    overall_confidence: float = Field(
        default=0.8, ge=0.0, le=1.0,
        description="Extraction confidence (lower = needs human review)"
    )
    low_confidence_items: list[str] = Field(
        default_factory=list,
        description="Items the model is uncertain about — flag for human review"
    )
    rag_context_used: bool = Field(
        default=False,
        description="Whether historical context from the knowledge base was used"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)


# ── RAG Models ────────────────────────────────────────────────────────────────

class DocumentChunk(BaseModel):
    """A chunk stored in the vector database."""
    chunk_id: str = Field(default_factory=lambda: str(uuid4()))
    meeting_id: str
    speaker: Optional[str] = None
    text: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    chunk_type: str = "transcript"  # "transcript" | "summary" | "action_item"
    metadata: dict = Field(default_factory=dict)


class RetrievedContext(BaseModel):
    """Context retrieved from the vector store for RAG."""
    chunks: list[DocumentChunk] = Field(default_factory=list)
    similarity_scores: list[float] = Field(default_factory=list)
    query: str = ""
    was_used: bool = False

    @property
    def context_text(self) -> str:
        if not self.chunks:
            return ""
        parts = []
        for chunk, score in zip(self.chunks, self.similarity_scores):
            source = f"[Past meeting | {chunk.metadata.get('date', 'unknown date')}]"
            parts.append(f"{source}\n{chunk.text}")
        return "\n\n---\n\n".join(parts)


# ── API Models ────────────────────────────────────────────────────────────────

class ProcessingRequest(BaseModel):
    """Request to process a meeting audio file."""
    meeting_title: Optional[str] = None
    meeting_date: Optional[str] = None
    participants: Optional[list[str]] = None
    project_name: Optional[str] = None
    additional_context: Optional[str] = None


class ProcessingResponse(BaseModel):
    """Response from the processing pipeline."""
    success: bool
    meeting_id: str
    minutes: Optional[MeetingMinutes] = None
    transcript: Optional[TranscriptionResult] = None
    error: Optional[str] = None
    processing_time_seconds: Optional[float] = None
