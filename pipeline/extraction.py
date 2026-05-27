"""
pipeline/extraction.py — LLM-powered structured extraction using Groq SDK directly.

Uses Groq's JSON mode (response_format={"type": "json_object"}) to force
structured output, then validates it through MeetingMinutes Pydantic model.
No instructor or openai SDK needed — pure groq Python package.
"""
from __future__ import annotations

import json
import time
from datetime import date
from typing import Optional

from loguru import logger

from config import settings
from pipeline.models import MeetingMinutes, RetrievedContext, TranscriptionResult


# ── Prompts ───────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert meeting analyst. Extract structured meeting minutes from transcripts.

CRITICAL RULES:
1. Only extract action items that have explicit commitments — "we should look into X" is NOT an action item.
2. Only extract decisions that were explicitly agreed upon.
3. Include source_quote for every action item and decision.
4. Add uncertain items to low_confidence_items instead of guessing.
5. You MUST respond with ONLY valid JSON — no markdown, no explanation, just the JSON object.

OUTPUT FORMAT — respond with this exact JSON structure:
{
  "meeting_id": "<uuid string>",
  "title": "<inferred title>",
  "meeting_type": "<standup|planning|retrospective|review|brainstorm|decision|other>",
  "date": "<YYYY-MM-DD>",
  "duration_minutes": <integer or null>,
  "participants": ["<name>", ...],
  "executive_summary": "<2-3 sentence summary>",
  "key_discussion_points": ["<point>", ...],
  "action_items": [
    {
      "id": "<short id>",
      "description": "<what needs to be done>",
      "owner": "<person name or null>",
      "deadline": "<deadline string or null>",
      "priority": "<high|medium|low>",
      "source_quote": "<exact quote from transcript or null>",
      "confidence": <0.0 to 1.0>
    }
  ],
  "decisions": [
    {
      "description": "<what was decided>",
      "rationale": "<why or null>",
      "made_by": "<who or null>",
      "source_quote": "<exact quote or null>"
    }
  ],
  "risks_and_blockers": [
    {
      "description": "<risk/blocker>",
      "owner": "<owner or null>",
      "severity": "<high|medium|low>"
    }
  ],
  "next_steps": ["<step>", ...],
  "next_meeting": "<date/time string or null>",
  "open_questions": ["<question>", ...],
  "overall_confidence": <0.0 to 1.0>,
  "low_confidence_items": ["<item description>", ...],
  "rag_context_used": false
}"""

RAG_BLOCK = """
## Historical Context (from past meetings)
Use this to identify recurring action items and provide continuity:

{context}

---
"""

USER_TEMPLATE = """Today's date: {today}

{rag_block}
## Meeting Transcript

{transcript}

## User-Provided Metadata
- Title hint: {title}
- Date: {meeting_date}
- Project/Team: {project}
- Known participants: {participants}
- Additional context: {context_note}

Extract comprehensive, structured meeting minutes as JSON only."""


# ── Extractor ─────────────────────────────────────────────────────────────────

class MeetingExtractor:

    def __init__(self) -> None:
        import httpx
        from groq import Groq
        self.client = Groq(
            api_key=settings.groq_api_key,
            http_client=httpx.Client(
                verify=settings.groq_ssl_verify,
                trust_env=True
            )
        )
        self.model = settings.llm_model
        self.temperature = settings.llm_temperature
        logger.info(f"[Extractor] Using Groq / {self.model}")

    def extract(
        self,
        transcript: TranscriptionResult,
        rag_context: Optional[RetrievedContext] = None,
        meeting_title: Optional[str] = None,
        meeting_date: Optional[str] = None,
        participants: Optional[list[str]] = None,
        project_name: Optional[str] = None,
        additional_context: Optional[str] = None,
    ) -> MeetingMinutes:

        logger.info("[Extractor] Starting LLM extraction...")
        start = time.time()

        # Build RAG block
        rag_block = ""
        if rag_context and rag_context.was_used and rag_context.chunks:
            rag_block = RAG_BLOCK.format(context=rag_context.context_text)
            logger.info(f"[Extractor] RAG context: {len(rag_context.chunks)} chunks")

        user_prompt = USER_TEMPLATE.format(
            today=date.today().isoformat(),
            rag_block=rag_block,
            transcript=transcript.to_formatted_transcript(),
            title=meeting_title or "Not specified",
            meeting_date=meeting_date or date.today().isoformat(),
            project=project_name or "Not specified",
            participants=", ".join(participants) if participants else "Not specified",
            context_note=additional_context or "None",
        )

        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            max_tokens=4096,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )

        raw_json = response.choices[0].message.content
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError as e:
            logger.error(f"[Extractor] JSON parse failed: {e}\nRaw: {raw_json[:500]}")
            raise RuntimeError(f"LLM returned invalid JSON: {e}")

        # Validate through Pydantic — coerces and validates all fields
        try:
            minutes = MeetingMinutes.model_validate(data)
        except Exception as e:
            logger.warning(f"[Extractor] Pydantic validation issue: {e} — attempting partial parse")
            # Fallback: fill required fields with defaults if missing
            data.setdefault("executive_summary", data.get("summary", "See transcript for details."))
            data.setdefault("key_discussion_points", [])
            data.setdefault("action_items", [])
            data.setdefault("decisions", [])
            data.setdefault("risks_and_blockers", [])
            data.setdefault("next_steps", [])
            data.setdefault("open_questions", [])
            data.setdefault("low_confidence_items", [])
            data.setdefault("overall_confidence", 0.7)
            minutes = MeetingMinutes.model_validate(data)

        minutes.rag_context_used = rag_context is not None and rag_context.was_used

        elapsed = time.time() - start
        logger.info(
            f"[Extractor] Done in {elapsed:.1f}s | "
            f"confidence={minutes.overall_confidence:.2f} | "
            f"action_items={len(minutes.action_items)} | "
            f"decisions={len(minutes.decisions)}"
        )

        if minutes.low_confidence_items:
            logger.warning(
                f"[Extractor] {len(minutes.low_confidence_items)} items need review"
            )

        return minutes


# ── Singleton ─────────────────────────────────────────────────────────────────

_extractor: Optional[MeetingExtractor] = None


def get_extractor() -> MeetingExtractor:
    global _extractor
    if _extractor is None:
        _extractor = MeetingExtractor()
    return _extractor


def extract_minutes(
    transcript: TranscriptionResult,
    rag_context: Optional[RetrievedContext] = None,
    **kwargs,
) -> MeetingMinutes:
    """Main entry point for the extraction pipeline."""
    return get_extractor().extract(transcript, rag_context=rag_context, **kwargs)
