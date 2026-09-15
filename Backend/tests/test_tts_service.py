"""Regression tests for synchronized Edge TTS synthesis."""

import asyncio
from unittest.mock import MagicMock, patch

import pytest

from app.services.tts_service import TTSSynthesisError, TTSService


class FakeCommunicate:
    def __init__(self, chunks):
        self._chunks = chunks

    async def stream(self):
        for chunk in self._chunks:
            yield chunk


def make_storage():
    storage = MagicMock()
    storage.get_object_url.return_value = "https://storage/audio.mp3"
    return storage


def test_synthesize_requests_word_boundaries_and_converts_ticks():
    storage = make_storage()
    chunks = [
        {"type": "audio", "data": b"mp3-data"},
        {
            "type": "WordBoundary",
            "text": "Bonjour",
            "offset": 12_340_000,
            "duration": 5_670_000,
        },
    ]

    with patch(
        "app.services.tts_service.edge_tts.Communicate",
        return_value=FakeCommunicate(chunks),
    ) as communicate:
        result = asyncio.run(
            TTSService(storage).synthesize("Bonjour", "batch-1", "row-1")
        )

    communicate.assert_called_once_with(
        "Bonjour",
        TTSService.DEFAULT_VOICE_FR,
        boundary="WordBoundary",
    )
    assert result.timings[0].word == "Bonjour"
    assert result.timings[0].offset_ms == 1234
    assert result.timings[0].duration_ms == 567
    assert result.duration_ms == 1801
    assert storage.put_object.call_count == 2


@pytest.mark.parametrize(
    ("chunks", "message"),
    [
        (
            [{"type": "audio", "data": b"mp3-data"}],
            "aucun timing de mot",
        ),
        (
            [
                {
                    "type": "WordBoundary",
                    "text": "Bonjour",
                    "offset": 0,
                    "duration": 3_000_000,
                }
            ],
            "aucune donnée audio",
        ),
    ],
)
def test_synthesize_rejects_incomplete_synchronized_result(chunks, message):
    storage = make_storage()

    with patch(
        "app.services.tts_service.edge_tts.Communicate",
        return_value=FakeCommunicate(chunks),
    ):
        with pytest.raises(TTSSynthesisError, match=message):
            asyncio.run(
                TTSService(storage).synthesize("Bonjour", "batch-1", "row-1")
            )

    storage.put_object.assert_not_called()


def test_synthesize_propagates_stream_failure_without_writing_files():
    storage = make_storage()
    communicate = MagicMock()

    async def failing_stream():
        raise TimeoutError("network timeout")
        yield  # pragma: no cover - makes this an async generator

    communicate.stream = failing_stream

    with patch(
        "app.services.tts_service.edge_tts.Communicate",
        return_value=communicate,
    ):
        with pytest.raises(TTSSynthesisError, match="synthèse vocale"):
            asyncio.run(
                TTSService(storage).synthesize("Bonjour", "batch-1", "row-1")
            )

    storage.put_object.assert_not_called()


def test_synthesize_retries_after_transient_stream_failure():
    storage = make_storage()
    successful_chunks = [
        {"type": "audio", "data": b"mp3-data"},
        {
            "type": "WordBoundary",
            "text": "Bonjour",
            "offset": 0,
            "duration": 3_000_000,
        },
    ]
    failing_communicate = MagicMock()

    async def failing_stream():
        raise TimeoutError("network timeout")
        yield  # pragma: no cover - makes this an async generator

    failing_communicate.stream = failing_stream

    with patch(
        "app.services.tts_service.edge_tts.Communicate",
        side_effect=[failing_communicate, FakeCommunicate(successful_chunks)],
    ) as communicate:
        result = asyncio.run(
            TTSService(storage).synthesize("Bonjour", "batch-1", "row-1")
        )

    assert result.timings[0].word == "Bonjour"
    assert communicate.call_count == 2


def test_synthesize_rejects_explicit_storage_failure():
    storage = make_storage()
    storage.put_object.return_value = False
    chunks = [
        {"type": "audio", "data": b"mp3-data"},
        {
            "type": "WordBoundary",
            "text": "Bonjour",
            "offset": 0,
            "duration": 3_000_000,
        },
    ]

    with patch(
        "app.services.tts_service.edge_tts.Communicate",
        return_value=FakeCommunicate(chunks),
    ):
        with pytest.raises(TTSSynthesisError, match="stockage du fichier audio"):
            asyncio.run(
                TTSService(storage).synthesize("Bonjour", "batch-1", "row-1")
            )

    storage.put_object.assert_called_once()