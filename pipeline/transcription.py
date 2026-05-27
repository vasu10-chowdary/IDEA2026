"""
pipeline/transcription.py — Transcription engine using Groq Whisper API.

Uses the Groq SDK directly (pure Python, no Rust/C compilation needed).
Groq provides Whisper-large-v3-turbo at ~189x real-time speed, free tier.

Supported providers:
  - groq_whisper   (DEFAULT — Groq Whisper API, fast and free)
  - assemblyai     (optional upgrade — speaker diarization built-in)
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from loguru import logger

from config import settings
from pipeline.models import SpeakerTurn, TranscriptionResult


# ── Base class ────────────────────────────────────────────────────────────────

class BaseTranscriber:
    def transcribe(self, audio_path: Path, **kwargs) -> TranscriptionResult:
        raise NotImplementedError


# ── Groq Whisper (DEFAULT) ────────────────────────────────────────────────────

class GroqWhisperTranscriber(BaseTranscriber):
    """
    Groq Whisper API — uses the groq Python SDK (pure Python, no compilation).
    Model: whisper-large-v3-turbo (fastest), or whisper-large-v3 (most accurate).
    """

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

    def transcribe(self, audio_path: Path, **kwargs) -> TranscriptionResult:
        logger.info(f"[Groq Whisper] Transcribing: {audio_path.name}")
        start = time.time()

        with open(audio_path, "rb") as f:
            response = self.client.audio.transcriptions.create(
                file=(audio_path.name, f),
                model="whisper-large-v3-turbo",
                response_format="verbose_json",
                timestamp_granularities=["segment"],
                language=kwargs.get("language", "en"),
            )

        elapsed = time.time() - start
        logger.info(f"[Groq Whisper] Done in {elapsed:.1f}s")

        # Parse segments into speaker turns
        turns: list[SpeakerTurn] = []
        segments = getattr(response, "segments", None) or []
        for seg in segments:
            if isinstance(seg, dict):
                text = seg.get("text", "").strip()
                start_t = seg.get("start")
                end_t = seg.get("end")
            else:
                text = getattr(seg, "text", "").strip()
                start_t = getattr(seg, "start", None)
                end_t = getattr(seg, "end", None)

            if text:
                turns.append(SpeakerTurn(
                    speaker="Speaker",
                    text=text,
                    start_time=start_t,
                    end_time=end_t,
                ))

        raw = getattr(response, "text", "") or " ".join(t.text for t in turns)

        return TranscriptionResult(
            raw_text=raw,
            speaker_turns=turns,
            language=getattr(response, "language", kwargs.get("language", "en")),
            duration_seconds=getattr(response, "duration", None),
            provider="groq_whisper",
            audio_file_name=audio_path.name,
        )


# ── AssemblyAI (optional — speaker diarization) ───────────────────────────────

class AssemblyAITranscriber(BaseTranscriber):
    """
    AssemblyAI — best-in-class speaker diarization.
    Requires ASSEMBLYAI_API_KEY and assemblyai package.
    """

    def __init__(self) -> None:
        import assemblyai as aai
        aai.settings.api_key = settings.assemblyai_api_key
        self.aai = aai

    def transcribe(self, audio_path: Path, **kwargs) -> TranscriptionResult:
        logger.info(f"[AssemblyAI] Transcribing: {audio_path.name}")
        start = time.time()

        config = self.aai.TranscriptionConfig(
            speaker_labels=True,
            speakers_expected=kwargs.get("speakers_expected"),
            language_code=kwargs.get("language", "en"),
        )
        transcriber = self.aai.Transcriber()
        transcript = transcriber.transcribe(str(audio_path), config=config)

        if transcript.status == self.aai.TranscriptStatus.error:
            raise RuntimeError(f"AssemblyAI error: {transcript.error}")

        elapsed = time.time() - start
        logger.info(f"[AssemblyAI] Done in {elapsed:.1f}s")

        turns: list[SpeakerTurn] = []
        if transcript.utterances:
            for utt in transcript.utterances:
                turns.append(SpeakerTurn(
                    speaker=f"Speaker {utt.speaker}",
                    text=utt.text,
                    start_time=utt.start / 1000.0,
                    end_time=utt.end / 1000.0,
                    confidence=utt.confidence,
                ))

        return TranscriptionResult(
            raw_text=transcript.text or "",
            speaker_turns=turns,
            language=kwargs.get("language", "en"),
            duration_seconds=getattr(transcript, "audio_duration", None),
            provider="assemblyai",
            audio_file_name=audio_path.name,
        )


# ── Factory ───────────────────────────────────────────────────────────────────

def get_transcriber() -> BaseTranscriber:
    provider = settings.transcription_provider
    logger.info(f"Using transcription provider: {provider}")

    if provider == "groq_whisper":
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY is required for groq_whisper provider")
        return GroqWhisperTranscriber()

    elif provider == "assemblyai":
        if not settings.assemblyai_api_key:
            raise ValueError("ASSEMBLYAI_API_KEY is required for assemblyai provider")
        return AssemblyAITranscriber()

    else:
        raise ValueError(
            f"Unknown transcription provider: {provider!r}. "
            "Valid options: 'groq_whisper', 'assemblyai'"
        )


def transcribe_audio(
    audio_path: Path,
    speakers_expected: Optional[int] = None,
    language: str = "en",
) -> TranscriptionResult:
    """Main entry point — transcribe an audio file."""
    from utils.audio_utils import preprocess_and_split_audio, cleanup_temp_file

    # Preprocess & split into chunks if necessary
    chunks = preprocess_and_split_audio(audio_path)

    transcriber = get_transcriber()

    # If there's only 1 chunk and its offset is 0, it means it's the original file (or compressed single file)
    if len(chunks) == 1 and chunks[0][1] == 0.0:
        actual_path, _ = chunks[0]
        try:
            result = transcriber.transcribe(
                actual_path,
                speakers_expected=speakers_expected,
                language=language,
            )
        finally:
            # If actual_path was compressed (i.e. not the original audio_path), clean it up
            if actual_path != audio_path:
                cleanup_temp_file(actual_path)
        return result

    # Multiple chunks!
    logger.info(f"[Transcriber] Processing {len(chunks)} chunks in sequence...")

    raw_texts = []
    all_turns = []
    total_duration = 0.0
    detected_lang = language

    for i, (chunk_path, offset_seconds) in enumerate(chunks):
        logger.info(f"[Transcriber] Transcribing chunk {i+1}/{len(chunks)} at offset {offset_seconds:.1f}s...")
        try:
            chunk_result = transcriber.transcribe(
                chunk_path,
                speakers_expected=speakers_expected,
                language=language,
            )

            # Adjust timestamps for speaker turns in this chunk
            for turn in chunk_result.speaker_turns:
                if turn.start_time is not None:
                    turn.start_time += offset_seconds
                if turn.end_time is not None:
                    turn.end_time += offset_seconds

            raw_texts.append(chunk_result.raw_text)
            all_turns.extend(chunk_result.speaker_turns)
            if chunk_result.duration_seconds:
                total_duration += chunk_result.duration_seconds
            detected_lang = chunk_result.language
        finally:
            # Cleanup the temporary chunk file
            cleanup_temp_file(chunk_path)

    merged_raw_text = " ".join(raw_texts)

    return TranscriptionResult(
        raw_text=merged_raw_text,
        speaker_turns=all_turns,
        language=detected_lang,
        duration_seconds=total_duration,
        provider="groq_whisper",
        audio_file_name=audio_path.name,
    )
