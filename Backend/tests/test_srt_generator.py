"""
Tests unitaires — SRTGenerator
===============================

Teste le formatage SRT, le groupage des mots en blocs et le stockage MinIO.

Lancer :
    cd Backend && python -m pytest tests/test_srt_generator.py -v
"""

import asyncio
import sys
import os
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.srt_generator import SRTGenerator, SRTBlock, WordTiming


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def wt(word: str, offset_ms: int, duration_ms: int = 300) -> WordTiming:
    """Raccourci pour créer un WordTiming."""
    return WordTiming(word=word, offset_ms=offset_ms, duration_ms=duration_ms)


def make_storage_mock(url: str = "http://minio/subtitles.srt") -> MagicMock:
    """Crée un StorageService mocké retournant une URL."""
    mock = MagicMock()
    mock.put_object.return_value = True
    mock.get_object_url.return_value = url
    return mock


# ---------------------------------------------------------------------------
# _format_timestamp
# ---------------------------------------------------------------------------

class TestFormatTimestamp:
    def test_zero_milliseconds(self):
        assert SRTGenerator._format_timestamp(0) == "00:00:00,000"

    def test_500ms(self):
        assert SRTGenerator._format_timestamp(500) == "00:00:00,500"

    def test_1500ms(self):
        assert SRTGenerator._format_timestamp(1500) == "00:00:01,500"

    def test_1_minute(self):
        assert SRTGenerator._format_timestamp(60_000) == "00:01:00,000"

    def test_90_seconds_and_500ms(self):
        assert SRTGenerator._format_timestamp(90_500) == "00:01:30,500"

    def test_1_hour(self):
        assert SRTGenerator._format_timestamp(3_600_000) == "01:00:00,000"

    def test_1_hour_1_minute_1_second(self):
        assert SRTGenerator._format_timestamp(3_661_000) == "01:01:01,000"

    def test_negative_clamped_to_zero(self):
        assert SRTGenerator._format_timestamp(-100) == "00:00:00,000"

    def test_millis_padding(self):
        # 5 ms → millis doit être "005"
        assert SRTGenerator._format_timestamp(5) == "00:00:00,005"


# ---------------------------------------------------------------------------
# _group_words
# ---------------------------------------------------------------------------

class TestGroupWords:
    def test_empty_timings_returns_empty_list(self):
        gen = SRTGenerator()
        blocks = gen._group_words([])
        assert blocks == []

    def test_single_word_produces_one_block(self):
        gen = SRTGenerator()
        blocks = gen._group_words([wt("Bonjour", 0, 500)])
        assert len(blocks) == 1
        assert blocks[0].sequence == 1
        assert blocks[0].start_ms == 0
        assert blocks[0].end_ms == 500
        assert blocks[0].lines == ["Bonjour"]

    def test_words_fitting_one_line(self):
        gen = SRTGenerator()
        # "Bonjour tout le monde" = 22 chars → tient en 1 ligne
        timings = [
            wt("Bonjour", 0, 300),
            wt("tout", 300, 200),
            wt("le", 500, 150),
            wt("monde", 650, 400),
        ]
        blocks = gen._group_words(timings)
        assert len(blocks) == 1
        assert len(blocks[0].lines) == 1
        assert "Bonjour" in blocks[0].lines[0]
        assert "monde" in blocks[0].lines[0]

    def test_line_overflow_creates_second_line(self):
        gen = SRTGenerator()
        # Construire une phrase qui dépasse 42 chars sur une ligne
        # "Une longue phrase qui dépasse la limite" → 39 chars → ok
        # mais on force un overflow avec des mots longs
        timings = [
            wt("Voici", 0, 200),
            wt("une", 200, 150),
            wt("phrase", 350, 200),
            wt("qui", 550, 150),
            wt("devrait", 700, 200),
            wt("passer", 900, 200),
            wt("sur", 1100, 150),
            wt("deux", 1250, 200),
            wt("lignes", 1450, 300),
        ]
        blocks = gen._group_words(timings)
        # Il peut y avoir 1 ou 2 blocs selon la longueur, mais jamais plus de
        # MAX_CHARS_PER_LINE chars par ligne
        for block in blocks:
            for line in block.lines:
                assert len(line) <= SRTGenerator.MAX_CHARS_PER_LINE, (
                    f"La ligne '{line}' dépasse {SRTGenerator.MAX_CHARS_PER_LINE} chars"
                )

    def test_max_lines_per_block_not_exceeded(self):
        gen = SRTGenerator()
        # Créer beaucoup de mots courts pour forcer plusieurs blocs
        timings = [wt(f"mot{i}", i * 200, 180) for i in range(30)]
        blocks = gen._group_words(timings)
        for block in blocks:
            assert len(block.lines) <= SRTGenerator.MAX_LINES_PER_BLOCK, (
                f"Bloc {block.sequence} a {len(block.lines)} lignes "
                f"(max={SRTGenerator.MAX_LINES_PER_BLOCK})"
            )

    def test_max_chars_per_line_not_exceeded(self):
        gen = SRTGenerator()
        timings = [wt(f"mot{i:02d}", i * 300, 250) for i in range(20)]
        blocks = gen._group_words(timings)
        for block in blocks:
            for line in block.lines:
                assert len(line) <= SRTGenerator.MAX_CHARS_PER_LINE

    def test_sequence_numbers_are_sequential(self):
        gen = SRTGenerator()
        timings = [wt(f"mot{i}", i * 200, 150) for i in range(20)]
        blocks = gen._group_words(timings)
        for i, block in enumerate(blocks, start=1):
            assert block.sequence == i

    def test_block_end_ms_equals_next_block_start_ms(self):
        gen = SRTGenerator()
        # Forcer plusieurs blocs en utilisant de nombreux mots
        timings = [wt(f"mot{i}", i * 300, 250) for i in range(20)]
        blocks = gen._group_words(timings)
        if len(blocks) >= 2:
            # end_ms du bloc N doit correspondre au début du bloc suivant
            for i in range(len(blocks) - 1):
                assert blocks[i].end_ms == blocks[i + 1].start_ms, (
                    f"Bloc {i}: end_ms={blocks[i].end_ms} != "
                    f"bloc {i+1}: start_ms={blocks[i+1].start_ms}"
                )

    def test_last_block_end_ms_is_last_word_offset_plus_duration(self):
        gen = SRTGenerator()
        timings = [
            wt("Premier", 0, 500),
            wt("mot", 500, 300),
            wt("final", 800, 400),
        ]
        blocks = gen._group_words(timings)
        assert blocks[-1].end_ms == 800 + 400  # offset + duration du dernier mot

    def test_blank_words_are_skipped(self):
        gen = SRTGenerator()
        timings = [
            wt("Bonjour", 0, 300),
            wt("  ", 300, 100),   # mot vide (espaces)
            wt("monde", 400, 300),
        ]
        blocks = gen._group_words(timings)
        assert len(blocks) == 1
        joined = " ".join(blocks[0].lines)
        assert "Bonjour" in joined
        assert "monde" in joined


# ---------------------------------------------------------------------------
# _build_srt_content
# ---------------------------------------------------------------------------

class TestBuildSrtContent:
    def test_empty_timings_returns_empty_string(self):
        gen = SRTGenerator()
        result = gen._build_srt_content([])
        assert result == ""

    def test_single_word_srt_structure(self):
        gen = SRTGenerator()
        result = gen._build_srt_content([wt("Bonjour", 0, 500)])
        lines = result.strip().splitlines()
        assert lines[0] == "1"                          # numéro de séquence
        assert "-->" in lines[1]                        # ligne de timestamp
        assert "00:00:00,000" in lines[1]               # timestamp début
        assert "00:00:00,500" in lines[1]               # timestamp fin
        assert lines[2] == "Bonjour"                    # texte

    def test_srt_ends_with_double_newline(self):
        gen = SRTGenerator()
        result = gen._build_srt_content([wt("Test", 0, 300)])
        assert result.endswith("\n\n")

    def test_multiple_blocks_numbered_sequentially(self):
        gen = SRTGenerator()
        # Forcer 2+ blocs
        timings = [wt(f"m{i:02d}", i * 400, 350) for i in range(20)]
        result = gen._build_srt_content(timings)
        blocks = [b for b in result.strip().split("\n\n") if b]
        first_line_nums = [int(b.splitlines()[0]) for b in blocks if b.splitlines()[0].isdigit()]
        assert first_line_nums == list(range(1, len(first_line_nums) + 1))

    def test_timestamp_format_in_srt(self):
        gen = SRTGenerator()
        timings = [wt("Hello", 1500, 2000)]
        result = gen._build_srt_content(timings)
        assert "00:00:01,500" in result
        assert "00:00:03,500" in result  # 1500 + 2000


# ---------------------------------------------------------------------------
# generate (async, run via asyncio.run)
# ---------------------------------------------------------------------------

class TestGenerateAsync:
    def test_empty_timings_stores_empty_srt_and_returns_url(self):
        gen = SRTGenerator()
        mock_storage = make_storage_mock("http://minio/empty.srt")

        url = asyncio.run(gen.generate([], "batch-1", "row-1", mock_storage))

        mock_storage.put_object.assert_called_once()
        call_args = mock_storage.put_object.call_args
        # Use .get with sentinel to avoid falsy b"" being swapped by `or`
        _sentinel = object()
        data = call_args.kwargs.get("data", _sentinel)
        if data is _sentinel:
            data = call_args[0][1] if len(call_args[0]) > 1 else _sentinel
        assert data == b""
        assert url == "http://minio/empty.srt"

    def test_correct_minio_key_used(self):
        gen = SRTGenerator()
        mock_storage = make_storage_mock()

        asyncio.run(gen.generate([wt("Test", 0, 300)], "batch-abc", "row-xyz", mock_storage))

        expected_key = "pipeline/batches/batch-abc/row-xyz/subtitles.srt"
        mock_storage.put_object.assert_called_once()
        call_args = mock_storage.put_object.call_args
        key_used = (
            call_args.kwargs.get("object_name")
            or (call_args[0][0] if call_args[0] else None)
        )
        assert key_used == expected_key

    def test_returns_url_from_storage(self):
        gen = SRTGenerator()
        expected_url = "http://minio/test/subtitles.srt"
        mock_storage = make_storage_mock(expected_url)

        url = asyncio.run(gen.generate([wt("Bonjour", 0, 500)], "b1", "r1", mock_storage))

        assert url == expected_url

    def test_storage_failure_returns_empty_string(self):
        gen = SRTGenerator()
        mock_storage = MagicMock()
        mock_storage.put_object.return_value = False
        mock_storage.get_object_url.return_value = None

        url = asyncio.run(gen.generate([wt("Test", 0, 200)], "b1", "r1", mock_storage))

        assert url == ""

    def test_generated_srt_content_is_utf8(self):
        gen = SRTGenerator()
        mock_storage = make_storage_mock()
        timings = [wt("Bonjour", 0, 300), wt("monde", 300, 400)]

        asyncio.run(gen.generate(timings, "b1", "r1", mock_storage))

        call_args = mock_storage.put_object.call_args
        data = call_args.kwargs.get("data") or (call_args[0][1] if call_args[0] else None)
        decoded = data.decode("utf-8")
        assert "Bonjour" in decoded
        assert "monde" in decoded


# ---------------------------------------------------------------------------
# SRTBlock.to_srt_entry
# ---------------------------------------------------------------------------

class TestSRTBlockToSrtEntry:
    def test_single_line_block(self):
        block = SRTBlock(sequence=1, start_ms=0, end_ms=2500, lines=["Bonjour monde"])
        entry = block.to_srt_entry(SRTGenerator._format_timestamp)
        assert entry.startswith("1\n")
        assert "00:00:00,000 --> 00:00:02,500" in entry
        assert "Bonjour monde" in entry
        assert entry.endswith("\n\n")

    def test_two_line_block(self):
        block = SRTBlock(
            sequence=2,
            start_ms=2500,
            end_ms=5000,
            lines=["Première ligne ici", "Deuxième ligne ici"],
        )
        entry = block.to_srt_entry(SRTGenerator._format_timestamp)
        assert entry.startswith("2\n")
        assert "Première ligne ici\nDeuxième ligne ici" in entry
