import json
import asyncio
import logging
from dataclasses import dataclass, asdict
from io import BytesIO
from typing import List, Optional

import edge_tts

from app.services.storage_service import StorageService


logger = logging.getLogger(__name__)


class TTSSynthesisError(RuntimeError):
    """Raised when Edge TTS cannot provide synchronized audio and word timings."""


@dataclass
class WordTiming:
    word: str
    offset_ms: int
    duration_ms: int


@dataclass
class TTSResult:
    mp3_url: str
    timings: List[WordTiming]
    duration_ms: int


# French-specific characters and common French words for language detection
_FRENCH_CHARS = set("àâäéèêëîïôùûüç")
_FRENCH_WORDS = {
    "le", "la", "les", "un", "une", "des", "est", "et",
    "en", "de", "du", "pour", "je", "tu", "il", "elle",
    "nous", "vous", "ils", "elles", "que", "qui", "dans",
    "sur", "avec", "par", "ce", "se", "ne", "pas",
}


class TTSService:
    DEFAULT_VOICE_FR = "fr-FR-DeniseNeural"
    DEFAULT_VOICE_EN = "en-US-JennyNeural"

    def __init__(self, storage_service: StorageService) -> None:
        self._storage = storage_service

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def synthesize(
        self,
        text: str,
        batch_id: str,
        row_id: str,
        language: str = "fr",
    ) -> TTSResult:
        """
        Synthesise *text* with Edge TTS, store the MP3 and timing JSON in
        MinIO (or MySQL fallback) and return a :class:`TTSResult`.

        Steps
        -----
        1. Select the voice based on *language* (or auto-detect if needed).
        2. Stream audio + WordBoundary events from edge-tts.
        3. Assemble the MP3 bytes in memory.
        4. Serialise timings to JSON.
        5. Upload both files to MinIO under
           ``pipeline/batches/{batch_id}/{row_id}/audio.mp3``
           ``pipeline/batches/{batch_id}/{row_id}/timings.json``.
        6. Return TTSResult with presigned URL and timing list.
        """
        # 1 — Voice selection
        effective_language = language or self._detect_language(text)
        voice = (
            self.DEFAULT_VOICE_FR
            if effective_language == "fr"
            else self.DEFAULT_VOICE_EN
        )

        # 2 — Streaming synthesis (20s timeout)
        communicate = edge_tts.Communicate(
            text,
            voice,
            boundary="WordBoundary",
        )
        audio_chunks: List[bytes] = []
        timings: List[WordTiming] = []

        async def _stream_tts():
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_chunks.append(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    timings.append(
                        WordTiming(
                            word=chunk["text"],
                            offset_ms=chunk["offset"] // 10_000,   # 100 ns → ms
                            duration_ms=chunk["duration"] // 10_000,
                        )
                    )

        try:
            await asyncio.wait_for(_stream_tts(), timeout=60.0)
        except Exception as exc:
            logger.exception(
                "TTSService: Edge TTS synthesis failed — batch_id=%s row_id=%s",
                batch_id,
                row_id,
            )
            raise TTSSynthesisError("La synthèse vocale Edge TTS a échoué.") from exc

        # 3 — Assemble MP3
        audio_bytes = b"".join(audio_chunks)

        # Audio and WordBoundary events are an indivisible result: allowing one
        # without the other would force the SRT/composer to invent a timeline.
        if not audio_bytes:
            raise TTSSynthesisError("Edge TTS n'a retourné aucune donnée audio.")
        if not timings:
            raise TTSSynthesisError(
                "Edge TTS n'a retourné aucun timing de mot (WordBoundary)."
            )

        # 4 — Compute total duration
        duration_ms = timings[-1].offset_ms + timings[-1].duration_ms
        logger.info(
            "TTSService: synthesis complete — batch_id=%s row_id=%s "
            "language=%s voice=%s text_length=%d text_prefix=%r boundaries=%d "
            "timing_start_ms=%d timing_end_ms=%d audio_bytes=%d",
            batch_id,
            row_id,
            effective_language,
            voice,
            len(text),
            text[:120],
            len(timings),
            timings[0].offset_ms,
            duration_ms,
            len(audio_bytes),
        )

        # 5 — MinIO keys
        mp3_key = f"pipeline/batches/{batch_id}/{row_id}/audio.mp3"
        timings_key = f"pipeline/batches/{batch_id}/{row_id}/timings.json"

        # Upload MP3
        self._storage.put_object(mp3_key, audio_bytes, content_type="audio/mpeg")

        # Serialise timings to JSON and upload
        timings_payload = json.dumps(
            [asdict(t) for t in timings], ensure_ascii=False
        ).encode("utf-8")
        self._storage.put_object(
            timings_key, timings_payload, content_type="application/json"
        )

        # 6 — Build URL for the MP3
        mp3_url = self._storage.get_object_url(mp3_key) or mp3_key

        return TTSResult(mp3_url=mp3_url, timings=timings, duration_ms=duration_ms)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _detect_language(self, text: str) -> str:
        """Simple heuristic: return 'fr' if French indicators are found, else 'en'."""
        if not text:
            return "fr"

        lowered = text.lower()

        # Check for French-specific diacritics
        for ch in lowered:
            if ch in _FRENCH_CHARS:
                return "fr"

        # Check for common French words (word-boundary comparison)
        words = set(lowered.split())
        if words & _FRENCH_WORDS:
            return "fr"

        return "en"
