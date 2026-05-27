"""
utils/audio_utils.py — Audio file utilities.

Handles:
  - Format validation and conversion to a standard format (mp3/wav)
  - File size checks
  - Temporary file management for processing
  - Basic audio metadata extraction
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Optional

from loguru import logger

SUPPORTED_FORMATS = {".mp3", ".mp4", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".wma"}
MAX_FILE_SIZE_MB = 500


def validate_audio_file(file_path: Path) -> None:
    """
    Validate that the file is a supported audio format and within size limits.
    Raises ValueError with a user-friendly message on failure.
    """
    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported file format: '{suffix}'. "
            f"Supported formats: {', '.join(sorted(SUPPORTED_FORMATS))}"
        )

    size_mb = file_path.stat().st_size / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise ValueError(
            f"File size ({size_mb:.1f} MB) exceeds the {MAX_FILE_SIZE_MB} MB limit."
        )


def save_uploaded_file(uploaded_bytes: bytes, filename: str) -> Path:
    """
    Save uploaded bytes to a temporary file and return the path.
    The caller is responsible for cleanup (use as context manager or call unlink()).
    """
    suffix = Path(filename).suffix.lower()
    tmp = tempfile.NamedTemporaryFile(
        delete=False, suffix=suffix, prefix="meeting_audio_"
    )
    tmp.write(uploaded_bytes)
    tmp.flush()
    tmp.close()
    path = Path(tmp.name)
    logger.info(f"[AudioUtils] Saved uploaded file to: {path}")
    return path


def get_audio_duration(file_path: Path) -> Optional[float]:
    """
    Get audio duration in seconds using pydub.
    Returns None if pydub is unavailable or file is unsupported.
    """
    try:
        from pydub import AudioSegment
        audio = AudioSegment.from_file(str(file_path))
        return len(audio) / 1000.0  # milliseconds → seconds
    except Exception as e:
        logger.warning(f"[AudioUtils] Could not get duration: {e}")
        return None


def format_duration(seconds: Optional[float]) -> str:
    """Format a duration in seconds to 'HH:MM:SS' or 'MM:SS'."""
    if seconds is None:
        return "Unknown"
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def cleanup_temp_file(path: Path) -> None:
    """Delete a temporary file, silently ignoring errors."""
    try:
        path.unlink(missing_ok=True)
    except Exception:
        pass


def preprocess_and_split_audio(
    file_path: Path,
    max_size_bytes: int = 24 * 1024 * 1024,
    chunk_length_min: int = 10,
) -> list[tuple[Path, float]]:
    """
    Preprocess an audio/video file.
    1. Initialise static-ffmpeg.
    2. Check the file size. If size is below max_size_bytes, return original file with 0.0 offset.
    3. If above max_size_bytes, attempt compression into mono 32kbps MP3 first.
    4. If compressed file size is still above max_size_bytes, split it into chunks of chunk_length_min minutes.
    5. Return list of tuples: (chunk_file_path, offset_seconds).
    The caller is responsible for cleanup of these files.
    """
    import os

    # 1. Initialise static-ffmpeg paths
    try:
        import static_ffmpeg
        static_ffmpeg.add_paths()
    except Exception as e:
        logger.warning(f"[AudioUtils] Failed to add static-ffmpeg paths: {e}")

    size_bytes = file_path.stat().st_size
    logger.info(f"[AudioUtils] Preprocessing audio file: {file_path.name} ({size_bytes / (1024*1024):.1f} MB)")

    if size_bytes <= max_size_bytes:
        logger.info(f"[AudioUtils] File is within limit. Processing directly.")
        return [(file_path, 0.0)]

    # 2. Attempt compression using pydub
    compressed_path = file_path.with_name(f"{file_path.stem}_compressed.mp3")
    try:
        from pydub import AudioSegment
        logger.info(f"[AudioUtils] Compressing to mono 32kbps MP3...")

        audio = AudioSegment.from_file(str(file_path))
        audio.export(str(compressed_path), format="mp3", bitrate="32k", parameters=["-ac", "1"])

        compressed_size = compressed_path.stat().st_size
        logger.info(f"[AudioUtils] Compression complete: {compressed_size / (1024*1024):.1f} MB")

        if compressed_size <= max_size_bytes:
            return [(compressed_path, 0.0)]

        # 3. Still too large. Let's chunk the compressed audio.
        logger.info(f"[AudioUtils] Compressed file is still too large ({compressed_size / (1024*1024):.1f} MB). Chunking...")

        chunk_length_ms = chunk_length_min * 60 * 1000
        duration_ms = len(audio)
        chunks_info = []

        num_chunks = (duration_ms + chunk_length_ms - 1) // chunk_length_ms
        logger.info(f"[AudioUtils] Splitting into {num_chunks} chunks of {chunk_length_min} minutes each...")

        for i in range(num_chunks):
            start_ms = i * chunk_length_ms
            end_ms = min(start_ms + chunk_length_ms, duration_ms)

            chunk = audio[start_ms:end_ms]
            chunk_name = f"{file_path.stem}_chunk_{i}.mp3"
            chunk_path = file_path.with_name(chunk_name)

            chunk.export(str(chunk_path), format="mp3", bitrate="32k", parameters=["-ac", "1"])
            offset_seconds = start_ms / 1000.0
            chunks_info.append((chunk_path, offset_seconds))
            logger.info(f"[AudioUtils] Exported chunk {i} ({chunk_path.stat().st_size / (1024*1024):.1f} MB) at offset {offset_seconds:.1f}s")

        # Cleanup the intermediate compressed path if we chunked
        cleanup_temp_file(compressed_path)
        return chunks_info

    except Exception as e:
        logger.error(f"[AudioUtils] Audio compression/chunking failed: {e}")
        # Cleanup compressed if created
        cleanup_temp_file(compressed_path)
        # Raise error so pipeline can explain it
        raise RuntimeError(
            f"File is too large ({size_bytes / (1024*1024):.1f} MB) and compression/chunking failed: {e}. "
            "Please upload a smaller file or a WAV/MP3 format directly."
        )
