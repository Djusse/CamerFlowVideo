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
    STREAM_ATTEMPTS = 3
    MIN_STREAM_TIMEOUT_SECONDS = 60.0
    MAX_STREAM_TIMEOUT_SECONDS = 180.0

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
        text = (text or "").strip()
        if not text:
            raise TTSSynthesisError("Edge TTS ne peut pas synthétiser un texte vide.")

        effective_language = language or self._detect_language(text)
        voice = (
            self.DEFAULT_VOICE_FR
            if effective_language == "fr"
            else self.DEFAULT_VOICE_EN
        )

        # 2 — Streaming synthesis. Le délai dépend légèrement de la longueur du
        # texte, avec des bornes strictes pour éviter qu'une connexion bloquée ne
        # monopolise un worker. Une nouvelle connexion est créée à chaque essai :
        # edge-tts ne garantit pas qu'un flux interrompu soit réutilisable.
        timeout_seconds = min(
            self.MAX_STREAM_TIMEOUT_SECONDS,
            max(
                self.MIN_STREAM_TIMEOUT_SECONDS,
                30.0 + len(text) / 15.0,
            ),
        )
        audio_chunks: List[bytes] = []
        timings: List[WordTiming] = []
        last_error: Optional[Exception] = None

        for attempt in range(1, self.STREAM_ATTEMPTS + 1):
            communicate = edge_tts.Communicate(
                text,
                voice,
                boundary="WordBoundary",
            )
            attempt_audio_chunks: List[bytes] = []
            attempt_timings: List[WordTiming] = []

            async def _stream_tts():
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        attempt_audio_chunks.append(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        attempt_timings.append(
                            WordTiming(
                                word=chunk["text"],
                                offset_ms=chunk["offset"] // 10_000,   # 100 ns → ms
                                duration_ms=chunk["duration"] // 10_000,
                            )
                        )

            try:
                await asyncio.wait_for(_stream_tts(), timeout=timeout_seconds)
                if not attempt_audio_chunks:
                    raise TTSSynthesisError(
                        "Edge TTS n'a retourné aucune donnée audio."
                    )
                if not attempt_timings:
                    raise TTSSynthesisError(
                        "Edge TTS n'a retourné aucun timing de mot (WordBoundary)."
                    )
                audio_chunks = attempt_audio_chunks
                timings = attempt_timings
                last_error = None
                break
            except TTSSynthesisError:
                # Un résultat structurellement incomplet ne sera pas réparé par
                # une reconnexion : conserver le diagnostic métier précis.
                raise
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.warning(
                    "TTSService: Edge TTS attempt failed — batch_id=%s row_id=%s "
                    "attempt=%d/%d error_type=%s text_length=%d",
                    batch_id,
                    row_id,
                    attempt,
                    self.STREAM_ATTEMPTS,
                    type(exc).__name__,
                    len(text),
                )
                if attempt < self.STREAM_ATTEMPTS:
                    await asyncio.sleep(float(attempt))

        if last_error is not None or not audio_chunks or not timings:
            error_type = type(last_error).__name__ if last_error else "IncompleteResult"
            logger.error(
                "TTSService: Edge TTS synthesis failed after retries — "
                "batch_id=%s row_id=%s attempts=%d error_type=%s "
                "audio_chunks=%d boundaries=%d text_length=%d",
                batch_id,
                row_id,
                self.STREAM_ATTEMPTS,
                error_type,
                len(audio_chunks),
                len(timings),
                len(text),
                exc_info=(
                    type(last_error),
                    last_error,
                    last_error.__traceback__,
                ) if last_error else False,
            )
            if last_error:
                raise TTSSynthesisError(
                    "La synthèse vocale Edge TTS a échoué après "
                    f"{self.STREAM_ATTEMPTS} tentatives ({error_type})."
                ) from last_error
            raise TTSSynthesisError(
                "La synthèse vocale Edge TTS a échoué : résultat incomplet."
            )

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
        if not self._storage.put_object(
            mp3_key,
            audio_bytes,
            content_type="audio/mpeg",
        ):
            raise TTSSynthesisError(
                "Le stockage du fichier audio Edge TTS a échoué."
            )

        # Serialise timings to JSON and upload
        timings_payload = json.dumps(
            [asdict(t) for t in timings], ensure_ascii=False
        ).encode("utf-8")
        if not self._storage.put_object(
            timings_key,
            timings_payload,
            content_type="application/json",
        ):
            raise TTSSynthesisError(
                "Le stockage des timings Edge TTS a échoué."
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
