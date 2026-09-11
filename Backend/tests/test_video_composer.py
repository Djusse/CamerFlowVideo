"""
Tests unitaires — VideoComposer
================================

Teste la composition multi-couches : fond (image ou dégradé), branding
(voile + logo), et l'export MP4 final via la méthode `compose`.

Lancer :
    cd Backend && python -m pytest tests/test_video_composer.py -v

Stratégie de mocking
--------------------
MoviePy, numpy et PIL ne sont pas nécessairement installés dans le venv
de test. On injecte des stubs dans sys.modules AVANT d'importer VideoComposer
pour éviter tout ImportError — même technique que celle utilisée pour
google.generativeai et groq dans test_pipeline_v2_properties.py.
"""

import sys
import os
import io
import logging
import types
from unittest.mock import MagicMock, patch, call

import pytest

# ─── sys.path ────────────────────────────────────────────────────────────────

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ─── Isolation du paquet `app.services` ──────────────────────────────────────
# `app/services/__init__.py` importe auth_service, storage_service, ai_service,
# social_publisher et workflow_orchestrator — donc python-jose, bcrypt, passlib,
# minio, google-generativeai, groq, edge-tts… Ce module de test n'exerce QUE
# video_composer. On injecte un paquet `app.services` minimal dont le __path__
# pointe vers le dossier réel : Python ne charge alors que le sous-module
# demandé, sans exécuter l'__init__ du paquet. Même technique que
# validate_multi_format_layout.py.
_SERVICES_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "app", "services")
)
if "app.services" not in sys.modules:
    _services_pkg = types.ModuleType("app.services")
    _services_pkg.__path__ = [_SERVICES_DIR]
    sys.modules["app.services"] = _services_pkg


# ─── Stubs pour les dépendances optionnelles ─────────────────────────────────

def _stub_module(full_name: str) -> types.ModuleType:
    """
    Insère un stub vide dans sys.modules pour `full_name` s'il est absent.
    Rattache aussi le sous-module en attribut sur le parent si celui-ci existe.
    Retourne le module (stub ou existant).
    """
    if full_name in sys.modules:
        return sys.modules[full_name]
    mod = types.ModuleType(full_name)
    sys.modules[full_name] = mod
    if "." in full_name:
        parent_name, attr = full_name.rsplit(".", 1)
        parent = sys.modules.get(parent_name)
        if parent is not None:
            setattr(parent, attr, mod)
    return mod


def _make_clip_mock(name: str = "Clip", *, size=(1080, 1920)):
    """
    Crée un mock de clip MoviePy.
    Expose les attributs/méthodes les plus utilisés avec un chaînage fluide.
    """
    mock = MagicMock(name=name)
    mock.size = size
    mock.duration = 5.0
    mock.h = 50
    mock.w = 200
    for method in (
        "set_opacity", "set_position", "set_start", "set_duration",
        "fadein", "set_audio", "fx",
    ):
        getattr(mock, method).return_value = mock
    mock.write_videofile.return_value = None
    return mock


def _setup_all_stubs():
    """
    Prépare tous les stubs nécessaires :
    - moviepy / moviepy.editor / moviepy.video.fx.all
    - numpy
    - PIL / PIL.Image
    """
    # ── numpy stub ──
    # Utiliser un MagicMock comme module numpy pour répondre à tout attribut
    np_mod = MagicMock(name="numpy")
    np_mod.__name__ = "numpy"
    np_mod.__spec__ = None
    # Attributs scalaires courants
    np_mod.uint8 = "uint8"
    np_mod.float32 = "float32"
    np_mod.float64 = "float64"
    np_mod.int32 = "int32"
    np_mod.short = "short"
    # Les appels de fonctions numpy retournent un MagicMock avec shape
    fake_array = MagicMock(name="ndarray")
    fake_array.shape = (1920, 1080, 3)
    fake_array.dtype = "uint8"
    fake_array.astype.return_value = fake_array
    fake_array.copy.return_value = fake_array
    fake_array.__getitem__ = MagicMock(return_value=fake_array)
    fake_array.__setitem__ = MagicMock()
    np_mod.array.return_value = fake_array
    np_mod.zeros.return_value = fake_array
    np_mod.linspace.return_value = fake_array
    np_mod.broadcast_to.return_value = fake_array
    sys.modules["numpy"] = np_mod

    # ── PIL stub ──
    pil_mod = _stub_module("PIL")
    pil_image_mod = _stub_module("PIL.Image")
    pil_draw_mod = _stub_module("PIL.ImageDraw")
    pil_font_mod = _stub_module("PIL.ImageFont")

    class _FakePILImage:
        LANCZOS = 1

        def __init__(self, size=(100, 100)):
            self.width, self.height = size
            self.size_attr = size

        def convert(self, mode):
            return self

        def resize(self, size, resample=None):
            return _FakePILImage(size)

        def crop(self, box):
            x0, y0, x1, y1 = box
            return _FakePILImage((x1 - x0, y1 - y0))

    class _FakeDraw:
        def textbbox(self, xy, text, font=None):
            return (0, 0, 100, 20)

        def text(self, xy, text, font=None, fill=None):
            pass

        def line(self, xy, fill=None, width=1):
            pass

        def rounded_rectangle(self, xy, radius=0, fill=None):
            pass

    pil_image_mod.open = MagicMock(return_value=_FakePILImage())
    pil_image_mod.new = MagicMock(return_value=_FakePILImage())
    pil_image_mod.LANCZOS = _FakePILImage.LANCZOS
    pil_draw_mod.Draw = MagicMock(return_value=_FakeDraw())
    pil_font_mod.truetype = MagicMock()
    pil_font_mod.load_default = MagicMock()

    pil_mod.Image = pil_image_mod
    pil_mod.ImageDraw = pil_draw_mod
    pil_mod.ImageFont = pil_font_mod

    # ── MoviePy stubs ──
    def _make_image_clip(arr, *args, **kwargs):
        shape = getattr(arr, "shape", (1920, 1080, 3))
        h, w = shape[0], shape[1]
        return _make_clip_mock("ImageClip", size=(w, h))

    def _make_color_clip(size=(1080, 1920), color=(0, 0, 0), **kwargs):
        return _make_clip_mock("ColorClip", size=size)

    def _make_composite(clips, size=(1080, 1920), **kwargs):
        return _make_clip_mock("CompositeVideoClip", size=size)

    MockImageClip = MagicMock(name="ImageClip", side_effect=_make_image_clip)
    MockColorClip = MagicMock(name="ColorClip", side_effect=_make_color_clip)
    MockCompositeVideoClip = MagicMock(name="CompositeVideoClip", side_effect=_make_composite)
    MockAudioFileClip = MagicMock(name="AudioFileClip", return_value=_make_clip_mock("AudioFileClip"))
    MockTextClip = MagicMock(name="TextClip", side_effect=lambda *a, **kw: _make_clip_mock("TextClip"))

    editor_mod = _stub_module("moviepy.editor")
    editor_mod.ImageClip = MockImageClip
    editor_mod.ColorClip = MockColorClip
    editor_mod.CompositeVideoClip = MockCompositeVideoClip
    editor_mod.AudioFileClip = MockAudioFileClip
    editor_mod.TextClip = MockTextClip

    moviepy_mod = _stub_module("moviepy")
    moviepy_mod.editor = editor_mod

    # moviepy.video and fx stubs (used in _build_text_layer)
    moviepy_video = _stub_module("moviepy.video")
    moviepy_video_fx = _stub_module("moviepy.video.fx")
    moviepy_video_fx_all = _stub_module("moviepy.video.fx.all")
    moviepy_video_fx_all.fadein = MagicMock(return_value=None)
    moviepy_mod.video = moviepy_video
    moviepy_video.fx = moviepy_video_fx
    moviepy_video_fx.all = moviepy_video_fx_all

    return {
        "ImageClip": MockImageClip,
        "ColorClip": MockColorClip,
        "CompositeVideoClip": MockCompositeVideoClip,
        "AudioFileClip": MockAudioFileClip,
        "TextClip": MockTextClip,
        "np": np_mod,
        "pil_image": pil_image_mod,
    }


# Injecter les stubs AVANT d'importer video_composer
_stubs = _setup_all_stubs()

from app.services.video_composer import (  # noqa: E402
    VideoComposer,
    VideoCompositionParams,
    _resolve_quality_mode,
    _supersample_factor,
    _wrap_balanced,
)


# ─── Helpers ─────────────────────────────────────────────────────────────────

def make_storage_mock(url: str = "http://minio/pipeline/batches/b1/r1/video.mp4") -> MagicMock:
    """Crée un StorageService mocké qui simule un upload réussi."""
    mock = MagicMock()
    mock.put_object.return_value = True
    mock.get_object_url.return_value = url
    return mock


def make_valid_params(**overrides) -> VideoCompositionParams:
    """Retourne des VideoCompositionParams valides avec valeurs par défaut."""
    defaults = dict(
        script="Voici un script de test pour la vidéo.",
        legende="Légende de test",
        timings=[
            {"word": "Voici", "offset_ms": 0, "duration_ms": 400},
            {"word": "un", "offset_ms": 400, "duration_ms": 300},
            {"word": "script", "offset_ms": 700, "duration_ms": 400},
            {"word": "de", "offset_ms": 1100, "duration_ms": 200},
            {"word": "test", "offset_ms": 1300, "duration_ms": 400},
            {"word": "pour", "offset_ms": 1700, "duration_ms": 300},
            {"word": "la", "offset_ms": 2000, "duration_ms": 200},
            {"word": "vidéo.", "offset_ms": 2200, "duration_ms": 500},
        ],
        audio_url="http://minio/audio.mp3",
        publication_type="video",
        plateforme_cible="TikTok",
        primary_color="#1a1a2e",
        secondary_color="#16213e",
        background_image_url=None,
        logo_url=None,
        branding_data=None,
    )
    defaults.update(overrides)
    return VideoCompositionParams(**defaults)


def _make_fake_png_bytes() -> bytes:
    """Retourne des bytes PNG minimaux valides (1×1 pixel)."""
    return (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00"
        b"\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
        b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Tests : _build_background
# ─────────────────────────────────────────────────────────────────────────────

class TestScriptSegments:
    def test_segments_use_words_from_tts_timings(self):
        from app.services.video_composer import _build_script_segments

        script = "Texte original avec une segmentation différente"
        timings = [
            {"word": "Mot", "offset_ms": 0, "duration_ms": 200},
            {"word": "réellement", "offset_ms": 200, "duration_ms": 300},
            {"word": "reconnu", "offset_ms": 500, "duration_ms": 300},
            {"word": "par", "offset_ms": 800, "duration_ms": 200},
            {"word": "Edge", "offset_ms": 1000, "duration_ms": 200},
            {"word": "TTS.", "offset_ms": 1200, "duration_ms": 300},
        ]
        assert _build_script_segments(script, timings) == [
            "Mot réellement reconnu par Edge",
            "TTS.",
        ]

    def test_segments_accept_word_timing_objects(self):
        from app.services.video_composer import _build_script_segments

        class Timing:
            def __init__(self, word):
                self.word = word

        timings = [
            Timing("L'entreprise"),
            Timing("est"),
            Timing("prête."),
        ]
        assert _build_script_segments("texte ignoré", timings) == [
            "L'entreprise est prête."
        ]

    def test_segments_are_empty_when_timings_have_no_words(self):
        from app.services.video_composer import _build_script_segments

        timings = [{"offset_ms": 0, "duration_ms": 500}]
        assert _build_script_segments("texte original", timings) == []


class TestWrapBalanced:
    """Retour à la ligne équilibré : pas de mot orphelin évitable.

    ``_wrap_balanced`` est une fonction pure (indépendante de PIL) : on peut
    donc la tester avec une fonction de mesure synthétique, sans passer par
    le stub PIL des autres tests (qui fige la largeur mesurée à 100 px).
    """

    @staticmethod
    def _char_width(text: str) -> int:
        """Mesure synthétique : une largeur proportionnelle au nombre de
        caractères, comme une police à largeur fixe."""
        return len(text)

    def test_reproduces_the_transformez_bug_report(self):
        """Cas rapporté : « ... fortune Transformez » laissait un mot seul."""
        from app.services.video_composer import _greedy_wrap_words

        words = "cela coûte une fortune Transformez".split()
        greedy = [" ".join(line) for line in _greedy_wrap_words(words, self._char_width, 22)]
        balanced = _wrap_balanced(words, self._char_width, 22)

        assert greedy[-1] == "Transformez", "le glouton doit reproduire le bug"
        assert balanced[-1] != "Transformez", (
            "le retour à la ligne équilibré doit éviter l'orphelin"
        )
        assert len(balanced) == len(greedy), (
            "le nombre de lignes ne doit jamais augmenter"
        )

    def test_reproduces_the_chaque_bug_report(self):
        """Cas rapporté : « ... commerciales Chaque » laissait un mot seul."""
        from app.services.video_composer import _greedy_wrap_words

        words = "structurer vos équipes commerciales Chaque".split()
        greedy = [" ".join(line) for line in _greedy_wrap_words(words, self._char_width, 35)]
        balanced = _wrap_balanced(words, self._char_width, 35)

        assert greedy[-1] == "Chaque", "le glouton doit reproduire le bug"
        assert balanced[-1] != "Chaque", (
            "le retour à la ligne équilibré doit éviter l'orphelin"
        )
        assert len(balanced) == len(greedy), (
            "le nombre de lignes ne doit jamais augmenter"
        )

    def test_single_word_stays_on_one_line(self):
        assert _wrap_balanced(["Chaque"], self._char_width, 5) == ["Chaque"]

    def test_empty_word_list_returns_empty(self):
        assert _wrap_balanced([], self._char_width, 20) == []

    def test_never_produces_more_lines_than_greedy(self):
        """Propriété fondamentale : équilibrer ne doit jamais rajouter de ligne."""
        from app.services.video_composer import _greedy_wrap_words

        samples = [
            "structurer vos équipes commerciales Chaque instant compte",
            "Optimisez la gestion de votre entreprise avec Megasoft",
            "un mot",
            "un",
            "a b c d e f g h i j k l m n o p",
        ]
        for text in samples:
            words = text.split()
            for max_width in (5, 10, 15, 20, 30, 50):
                greedy = _greedy_wrap_words(words, self._char_width, max_width)
                balanced = _wrap_balanced(words, self._char_width, max_width)
                assert len(balanced) <= len(greedy), (
                    f"{text!r} @ {max_width}: {len(balanced)} > {len(greedy)}"
                )
                # Reconstituer les mots doit redonner le texte d'origine.
                assert " ".join(" ".join(balanced).split()) == " ".join(words)

    def test_never_leaves_an_orphan_when_a_valid_rebalance_exists(self):
        """Si une répartition à largeur égale évite l'orphelin, elle est choisie.

        Vérifié par force brute sur toutes les coupures contigués possibles :
        s'il existe une partition en ``k`` lignes (même nombre de lignes que
        le glouton) qui respecte ``max_width`` et ne se termine pas par un mot
        unique, alors ``_wrap_balanced`` ne doit pas non plus se terminer par
        un mot unique.
        """
        from app.services.video_composer import _greedy_wrap_words

        samples = [
            "cela coûte une fortune Transformez",
            "structurer vos équipes commerciales Chaque",
            "Nous vous accompagnons pas à pas Toujours",
        ]
        for text in samples:
            words = text.split()
            n = len(words)
            for max_width in range(10, 40):
                target_lines = len(_greedy_wrap_words(words, self._char_width, max_width))
                if target_lines <= 1 or target_lines >= n:
                    continue

                # Force brute : toutes les coupures contigués en `target_lines`
                # groupes, ne retenir que celles respectant `max_width`.
                def _partitions(k, start=0):
                    if k == 1:
                        yield [words[start:n]]
                        return
                    for cut in range(start + 1, n - (k - 1) + 1):
                        for rest in _partitions(k - 1, cut):
                            yield [words[start:cut]] + rest

                valid_splits = [
                    split for split in _partitions(target_lines)
                    if all(self._char_width(" ".join(g)) <= max_width for g in split)
                ]
                if not valid_splits:
                    continue
                a_fix_exists = any(len(split[-1]) > 1 for split in valid_splits)
                if not a_fix_exists:
                    continue

                balanced = _wrap_balanced(words, self._char_width, max_width)
                assert len(balanced[-1].split()) > 1, (
                    f"orphelin évitable pour {text!r} @ max_width={max_width}: "
                    f"{balanced} (une répartition sans orphelin existe)"
                )

    def test_supersample_factor_matches_quality_scale(self):
        """Sur-échantillonnage plus fort quand la résolution est plus réduite."""
        assert _supersample_factor(1.0) == 1
        assert _supersample_factor(0.75) == 2
        assert _supersample_factor(0.5) == 2
        assert _supersample_factor(0.25) == 4


class TestSynchronizedTextLayer:
    def test_rejects_subtitles_without_tts_timings(self):
        composer = VideoComposer()

        with pytest.raises(ValueError, match="timings TTS sont requis"):
            composer._build_text_layer(
                width=1080,
                height=1920,
                script_segments=["Sous-titre non synchronisé"],
                timings=[],
                font_path=None,
                audio_duration_ms=10_000,
            )

    def test_final_subtitle_ends_at_word_boundary_not_audio_duration(self):
        composer = VideoComposer()
        created_clips = []

        def make_recording_clip(*args, **kwargs):
            clip = _make_clip_mock("RecordedSubtitle")
            clip.set_start.side_effect = lambda value: setattr(clip, "recorded_start", value) or clip
            clip.set_duration.side_effect = lambda value: setattr(clip, "recorded_duration", value) or clip
            created_clips.append(clip)
            return clip

        with patch(
            "app.services.video_composer.ImageClip",
            side_effect=make_recording_clip,
        ):
            composer._build_text_layer(
                width=1080,
                height=1920,
                script_segments=["Bonjour monde"],
                timings=[
                    {"word": "Bonjour", "offset_ms": 500, "duration_ms": 300},
                    {"word": "monde", "offset_ms": 1000, "duration_ms": 400},
                ],
                font_path=None,
                audio_duration_ms=5000,
            )

        subtitle = created_clips[0]
        assert subtitle.recorded_start == 0.5
        assert abs(subtitle.recorded_duration - 0.9) < 1e-9


class TestBuildBackground:
    """Tests pour VideoComposer._build_background."""

    def test_with_image_tiktok_returns_non_null_clip(self):
        """
        _build_background avec une image de fond pour TikTok doit retourner
        un clip non-nul.
        _Requirements: 7.2, 7.3
        """
        width, height = VideoComposer.RESOLUTIONS["TikTok"]  # (1080, 1920)

        composer = VideoComposer()

        with patch("httpx.Client") as MockClient:
            mock_response = MagicMock()
            mock_response.content = _make_fake_png_bytes()
            mock_response.raise_for_status.return_value = None
            mock_ctx = MagicMock()
            mock_ctx.__enter__ = MagicMock(return_value=mock_ctx)
            mock_ctx.__exit__ = MagicMock(return_value=False)
            mock_ctx.get.return_value = mock_response
            MockClient.return_value = mock_ctx

            clip = composer._build_background(
                width, height,
                background_image_url="http://example.com/bg.png",
                primary_color="#1a1a2e",
                secondary_color="#16213e",
            )

        assert clip is not None, "_build_background doit retourner un clip non-nul"

    def test_with_image_linkedin_returns_non_null_clip(self):
        """
        _build_background avec une image de fond pour LinkedIn doit retourner
        un clip non-nul.
        _Requirements: 7.2, 7.3
        """
        width, height = VideoComposer.RESOLUTIONS["LinkedIn"]  # (1920, 1080)

        composer = VideoComposer()

        with patch("httpx.Client") as MockClient:
            mock_response = MagicMock()
            mock_response.content = _make_fake_png_bytes()
            mock_response.raise_for_status.return_value = None
            mock_ctx = MagicMock()
            mock_ctx.__enter__ = MagicMock(return_value=mock_ctx)
            mock_ctx.__exit__ = MagicMock(return_value=False)
            mock_ctx.get.return_value = mock_response
            MockClient.return_value = mock_ctx

            clip = composer._build_background(
                width, height,
                background_image_url="http://example.com/bg.png",
                primary_color="#1a1a2e",
                secondary_color="#16213e",
            )

        assert clip is not None, "_build_background (LinkedIn) doit retourner un clip non-nul"

    def test_with_image_correct_resolution_used_per_platform(self):
        """
        Les constantes de résolution de VideoComposer correspondent aux
        dimensions attendues pour chaque plateforme.

        Facebook est un carré 1:1 (1080×1080) et non un portrait 9:16 :
        c'est la décision métier validée côté produit.
        _Requirements: 7.3
        """
        assert VideoComposer.RESOLUTIONS["TikTok"] == (1080, 1920)
        assert VideoComposer.RESOLUTIONS["Facebook"] == (1080, 1080)
        assert VideoComposer.RESOLUTIONS["LinkedIn"] == (1920, 1080)
        assert VideoComposer.RESOLUTIONS["YouTube"] == (1920, 1080)

    def test_without_image_returns_non_null_clip(self):
        """
        _build_background sans image (dégradé) doit retourner un clip non-nul.
        _Requirements: 7.2
        """
        composer = VideoComposer()
        clip = composer._build_background(
            1080, 1920,
            background_image_url=None,
            primary_color="#1a1a2e",
            secondary_color="#16213e",
        )
        assert clip is not None, (
            "_build_background sans image doit retourner un clip non-nul (dégradé)"
        )

    def test_without_image_does_not_call_httpx(self):
        """
        _build_background sans image ne doit PAS faire d'appel réseau.
        _Requirements: 7.2
        """
        composer = VideoComposer()

        with patch("httpx.Client") as MockClient:
            composer._build_background(
                1080, 1920,
                background_image_url=None,
                primary_color="#1a1a2e",
                secondary_color="#16213e",
            )
            MockClient.assert_not_called()

    def test_tiktok_is_portrait_format(self):
        """TikTok doit utiliser le format portrait (largeur < hauteur)."""
        w, h = VideoComposer.RESOLUTIONS["TikTok"]
        assert h > w, f"TikTok doit être en portrait, got ({w}, {h})"

    def test_linkedin_is_landscape_format(self):
        """LinkedIn doit utiliser le format paysage (largeur > hauteur)."""
        w, h = VideoComposer.RESOLUTIONS["LinkedIn"]
        assert w > h, f"LinkedIn doit être en paysage, got ({w}, {h})"

    def test_resolutions_constant_covers_all_platforms(self):
        """
        La constante RESOLUTIONS doit couvrir TikTok, Facebook et LinkedIn.
        _Requirements: 7.3
        """
        assert "TikTok" in VideoComposer.RESOLUTIONS
        assert "Facebook" in VideoComposer.RESOLUTIONS
        assert "LinkedIn" in VideoComposer.RESOLUTIONS

    def test_facebook_is_square_format(self):
        """Facebook doit être carré 1:1 (largeur == hauteur)."""
        w, h = VideoComposer.RESOLUTIONS["Facebook"]
        assert w == h, f"Facebook doit être carré, got ({w}, {h})"

    def test_resolutions_are_derived_from_platform_formats(self):
        """
        RESOLUTIONS ne doit jamais diverger de PLATFORM_FORMATS : c'est la
        source unique de vérité (fin des valeurs contradictoires pour Facebook).
        """
        for platform, config in VideoComposer.PLATFORM_FORMATS.items():
            assert VideoComposer.RESOLUTIONS[platform] == (
                config["width"],
                config["height"],
            ), f"Résolution désynchronisée pour {platform}"

    def test_platform_formats_declare_coherent_ratio(self):
        """Chaque format déclare un ratio cohérent avec ses dimensions."""
        expected = {
            "TikTok": "9:16",
            "Facebook": "1:1",
            "LinkedIn": "16:9",
            "YouTube": "16:9",
        }
        assert set(VideoComposer.PLATFORM_FORMATS) == set(expected)
        for platform, ratio in expected.items():
            config = VideoComposer.PLATFORM_FORMATS[platform]
            assert config["ratio"] == ratio, platform
            assert config["fps"] > 0, platform

    def test_with_inaccessible_image_falls_back_to_gradient(self):
        """
        Si l'URL d'image est inaccessible, _build_background doit basculer
        silencieusement vers le dégradé programmatique (pas d'exception).
        _Requirements: 7.2
        """
        composer = VideoComposer()

        with patch("httpx.Client") as MockClient:
            import httpx as _httpx
            mock_ctx = MagicMock()
            mock_ctx.__enter__ = MagicMock(return_value=mock_ctx)
            mock_ctx.__exit__ = MagicMock(return_value=False)
            mock_ctx.get.side_effect = _httpx.RequestError("Connection refused")
            MockClient.return_value = mock_ctx

            # Ne doit pas lever d'exception
            try:
                clip = composer._build_background(
                    1080, 1920,
                    background_image_url="http://unreachable.example.com/bg.png",
                    primary_color="#1a1a2e",
                    secondary_color="#16213e",
                )
            except Exception as exc:
                pytest.fail(
                    f"_build_background avec image inaccessible a levé : {exc}"
                )

        assert clip is not None


# ─────────────────────────────────────────────────────────────────────────────
# Tests : _build_branding_overlay
# ─────────────────────────────────────────────────────────────────────────────

class TestBuildBrandingOverlay:
    """Tests pour VideoComposer._build_branding_overlay."""

    def test_without_logo_returns_clip_without_exception(self):
        """
        _build_branding_overlay avec logo_url=None doit retourner un clip
        sans lever d'exception.
        _Requirements: 7.4
        """
        composer = VideoComposer()
        try:
            clip = composer._build_branding_overlay(1080, 1920, logo_url=None)
        except Exception as exc:
            pytest.fail(
                f"_build_branding_overlay(logo_url=None) a levé une exception "
                f"inattendue : {exc}"
            )
        assert clip is not None, (
            "_build_branding_overlay sans logo doit retourner un clip non-nul"
        )

    def test_without_logo_does_not_call_httpx(self):
        """
        Sans logo_url, aucun appel réseau ne doit être effectué.
        _Requirements: 7.4
        """
        composer = VideoComposer()
        with patch("httpx.Client") as MockClient:
            composer._build_branding_overlay(1080, 1920, logo_url=None)
            MockClient.assert_not_called()

    def test_with_inaccessible_logo_does_not_raise(self):
        """
        Si le logo_url pointe vers une ressource inaccessible (erreur réseau),
        la méthode ne doit pas lever d'exception.
        _Requirements: 7.4
        """
        composer = VideoComposer()

        with patch("httpx.Client") as MockClient:
            import httpx as _httpx
            mock_ctx = MagicMock()
            mock_ctx.__enter__ = MagicMock(return_value=mock_ctx)
            mock_ctx.__exit__ = MagicMock(return_value=False)
            mock_ctx.get.side_effect = _httpx.RequestError("Connection refused")
            MockClient.return_value = mock_ctx

            try:
                clip = composer._build_branding_overlay(
                    1080, 1920, logo_url="http://unreachable.example.com/logo.png"
                )
            except Exception as exc:
                pytest.fail(
                    f"_build_branding_overlay avec logo inaccessible a levé : {exc}"
                )

        assert clip is not None

    def test_with_logo_calls_httpx_client(self):
        """
        Avec un logo_url valide, la méthode doit tenter un téléchargement.
        _Requirements: 7.4
        """
        composer = VideoComposer()

        with patch("httpx.Client") as MockClient:
            mock_response = MagicMock()
            mock_response.content = _make_fake_png_bytes()
            mock_response.raise_for_status.return_value = None
            mock_ctx = MagicMock()
            mock_ctx.__enter__ = MagicMock(return_value=mock_ctx)
            mock_ctx.__exit__ = MagicMock(return_value=False)
            mock_ctx.get.return_value = mock_response
            MockClient.return_value = mock_ctx

            clip = composer._build_branding_overlay(
                1080, 1920, logo_url="http://example.com/logo.png"
            )

        MockClient.assert_called_once()
        assert clip is not None

    def test_overlay_does_not_raise_on_all_platforms(self):
        """
        _build_branding_overlay ne doit pas lever d'exception pour aucune
        des plateformes supportées.
        _Requirements: 7.4
        """
        composer = VideoComposer()
        for platform, (w, h) in VideoComposer.RESOLUTIONS.items():
            try:
                clip = composer._build_branding_overlay(w, h, logo_url=None)
                assert clip is not None, f"Clip None pour {platform}"
            except Exception as exc:
                pytest.fail(
                    f"_build_branding_overlay a levé pour {platform}: {exc}"
                )


# ─────────────────────────────────────────────────────────────────────────────
# Tests : format de sortie vidéo (compose) — mock complet
# ─────────────────────────────────────────────────────────────────────────────

class TestCompose:
    """
    Tests pour VideoComposer.compose.

    Tous les appels système (httpx, storage, fichiers temporaires) sont mockés
    pour tester uniquement la logique d'assemblage et le bon format du chemin
    MinIO.

    Note: compose() est une méthode synchrone (non-async).
    """

    def _run_compose(self, composer, params, batch_id, row_id, storage):
        """Appel direct de compose() (synchrone)."""
        return composer.compose(params, batch_id, row_id, storage)

    def _make_compose_patches(self):
        """
        Retourne un dict de patches communs pour tous les tests de compose().
        Isole les I/O (httpx, fichiers temporaires, os.remove).
        """
        import tempfile

        # Préparer les mocks fichiers temporaires
        fake_audio_path = "/tmp/fake_audio_test.mp3"
        fake_video_path = "/tmp/fake_video_test.mp4"

        return {
            "fake_audio_path": fake_audio_path,
            "fake_video_path": fake_video_path,
        }

    def test_compose_calls_storage_put_object_with_correct_minio_key(self):
        """
        compose() doit appeler storage_service.put_object avec la clé MinIO
        pipeline/batches/{batch_id}/{row_id}/video.mp4.
        _Requirements: 7.8
        """
        composer = VideoComposer()
        storage = make_storage_mock()
        params = make_valid_params()
        batch_id = "batch-abc"
        row_id = "row-xyz"
        expected_key = f"pipeline/batches/{batch_id}/{row_id}/video.mp4"

        with patch("httpx.Client") as MockClient, \
             patch("tempfile.mkstemp") as mock_mkstemp, \
             patch("os.fdopen") as mock_fdopen, \
             patch("builtins.open") as mock_open, \
             patch("os.path.exists", return_value=False), \
             patch("os.remove"):

            # Mock httpx.Client (utilisé pour l'audio)
            mock_response = MagicMock()
            mock_response.content = b"fake_mp3_data"
            mock_response.raise_for_status.return_value = None
            mock_http_ctx = MagicMock()
            mock_http_ctx.__enter__ = MagicMock(return_value=mock_http_ctx)
            mock_http_ctx.__exit__ = MagicMock(return_value=False)
            mock_http_ctx.get.return_value = mock_response
            MockClient.return_value = mock_http_ctx

            # Mock tempfile.mkstemp → retourne (fd, path)
            mock_mkstemp.side_effect = [
                (10, "/tmp/fake_audio.mp3"),
                (11, "/tmp/fake_video.mp4"),
            ]

            # Mock os.fdopen (écriture audio)
            mock_fdopen_ctx = MagicMock()
            mock_fdopen_ctx.__enter__ = MagicMock(return_value=mock_fdopen_ctx)
            mock_fdopen_ctx.__exit__ = MagicMock(return_value=False)
            mock_fdopen.return_value = mock_fdopen_ctx

            # Mock open (lecture vidéo pour upload)
            mock_file_ctx = MagicMock()
            mock_file_ctx.__enter__ = MagicMock(return_value=mock_file_ctx)
            mock_file_ctx.__exit__ = MagicMock(return_value=False)
            mock_file_ctx.read.return_value = b"fake_video_bytes"
            mock_open.return_value = mock_file_ctx

            self._run_compose(composer, params, batch_id, row_id, storage)

        storage.put_object.assert_called_once()
        call_kwargs = storage.put_object.call_args
        # Récupérer object_name quel que soit le mode d'appel
        if call_kwargs.kwargs.get("object_name"):
            object_name = call_kwargs.kwargs["object_name"]
        elif call_kwargs[0]:
            object_name = call_kwargs[0][0]
        else:
            object_name = None

        assert object_name == expected_key, (
            f"Clé MinIO incorrecte : attendu '{expected_key}', obtenu '{object_name}'"
        )

    def test_compose_returns_url_from_storage(self):
        """
        compose() doit retourner l'URL fournie par storage_service.get_object_url.
        _Requirements: 7.8
        """
        expected_url = "http://minio/pipeline/batches/b1/r1/video.mp4"
        composer = VideoComposer()
        storage = make_storage_mock(url=expected_url)
        params = make_valid_params()

        with patch("httpx.Client") as MockClient, \
             patch("tempfile.mkstemp") as mock_mkstemp, \
             patch("os.fdopen") as mock_fdopen, \
             patch("builtins.open") as mock_open, \
             patch("os.path.exists", return_value=False), \
             patch("os.remove"):

            mock_response = MagicMock()
            mock_response.content = b"fake_mp3"
            mock_response.raise_for_status.return_value = None
            mock_http_ctx = MagicMock()
            mock_http_ctx.__enter__ = MagicMock(return_value=mock_http_ctx)
            mock_http_ctx.__exit__ = MagicMock(return_value=False)
            mock_http_ctx.get.return_value = mock_response
            MockClient.return_value = mock_http_ctx

            mock_mkstemp.side_effect = [
                (10, "/tmp/audio.mp3"),
                (11, "/tmp/video.mp4"),
            ]

            mock_fdopen_ctx = MagicMock()
            mock_fdopen_ctx.__enter__ = MagicMock(return_value=mock_fdopen_ctx)
            mock_fdopen_ctx.__exit__ = MagicMock(return_value=False)
            mock_fdopen.return_value = mock_fdopen_ctx

            mock_file_ctx = MagicMock()
            mock_file_ctx.__enter__ = MagicMock(return_value=mock_file_ctx)
            mock_file_ctx.__exit__ = MagicMock(return_value=False)
            mock_file_ctx.read.return_value = b"fake_video"
            mock_open.return_value = mock_file_ctx

            url = self._run_compose(composer, params, "b1", "r1", storage)

        assert url == expected_url, (
            f"URL retournée incorrecte : attendu '{expected_url}', obtenu '{url}'"
        )

    def test_compose_minio_key_pattern_matches_spec(self):
        """
        La clé MinIO générée doit correspondre au pattern
        pipeline/batches/{batch_id}/{row_id}/video.mp4 pour plusieurs
        combinaisons de batch_id et row_id.
        _Requirements: 7.8
        """
        test_cases = [
            ("batch-001", "row-001"),
            ("my-batch-123", "row-abc-456"),
            ("b", "r"),
        ]
        for batch_id, row_id in test_cases:
            composer = VideoComposer()
            storage = make_storage_mock()
            params = make_valid_params()

            with patch("httpx.Client") as MockClient, \
                 patch("tempfile.mkstemp") as mock_mkstemp, \
                 patch("os.fdopen") as mock_fdopen, \
                 patch("builtins.open") as mock_open, \
                 patch("os.path.exists", return_value=False), \
                 patch("os.remove"):

                mock_response = MagicMock()
                mock_response.content = b"mp3"
                mock_response.raise_for_status.return_value = None
                mock_http_ctx = MagicMock()
                mock_http_ctx.__enter__ = MagicMock(return_value=mock_http_ctx)
                mock_http_ctx.__exit__ = MagicMock(return_value=False)
                mock_http_ctx.get.return_value = mock_response
                MockClient.return_value = mock_http_ctx

                mock_mkstemp.side_effect = [(10, "/tmp/a.mp3"), (11, "/tmp/v.mp4")]

                mock_fdopen_ctx = MagicMock()
                mock_fdopen_ctx.__enter__ = MagicMock(return_value=mock_fdopen_ctx)
                mock_fdopen_ctx.__exit__ = MagicMock(return_value=False)
                mock_fdopen.return_value = mock_fdopen_ctx

                mock_file_ctx = MagicMock()
                mock_file_ctx.__enter__ = MagicMock(return_value=mock_file_ctx)
                mock_file_ctx.__exit__ = MagicMock(return_value=False)
                mock_file_ctx.read.return_value = b"vid"
                mock_open.return_value = mock_file_ctx

                self._run_compose(composer, params, batch_id, row_id, storage)

            expected_key = f"pipeline/batches/{batch_id}/{row_id}/video.mp4"
            call_kwargs = storage.put_object.call_args
            object_name = (
                call_kwargs.kwargs.get("object_name")
                or (call_kwargs[0][0] if call_kwargs[0] else None)
            )
            assert object_name == expected_key, (
                f"Clé MinIO incorrecte pour batch={batch_id} row={row_id} : "
                f"attendu '{expected_key}', obtenu '{object_name}'"
            )


# ─────────────────────────────────────────────────────────────────────────────
# Tests : VideoCompositionParams
# ─────────────────────────────────────────────────────────────────────────────

class TestVideoCompositionParams:
    """Tests sur le dataclass VideoCompositionParams."""

    def test_required_fields(self):
        """VideoCompositionParams doit accepter les 6 champs obligatoires."""
        params = VideoCompositionParams(
            script="Script",
            legende="Légende",
            timings=[],
            audio_url="http://audio.mp3",
            publication_type="video",
            plateforme_cible="TikTok",
        )
        assert params.script == "Script"
        assert params.plateforme_cible == "TikTok"

    def test_optional_fields_default_to_none(self):
        """Les champs optionnels doivent avoir des valeurs par défaut sensées."""
        params = VideoCompositionParams(
            script="S", legende="L", timings=[],
            audio_url="http://x", publication_type="video", plateforme_cible="TikTok",
        )
        assert params.background_image_url is None
        assert params.logo_url is None
        assert params.branding_data is None

    def test_default_colors(self):
        """Les couleurs par défaut doivent être celles spécifiées dans le design."""
        params = VideoCompositionParams(
            script="S", legende="L", timings=[],
            audio_url="http://x", publication_type="video", plateforme_cible="TikTok",
        )
        assert params.primary_color == "#1a1a2e"
        assert params.secondary_color == "#16213e"

    def test_custom_colors_accepted(self):
        """Les couleurs personnalisées doivent être acceptées."""
        params = VideoCompositionParams(
            script="S", legende="L", timings=[],
            audio_url="http://x", publication_type="video", plateforme_cible="TikTok",
            primary_color="#ff0000",
            secondary_color="#00ff00",
        )
        assert params.primary_color == "#ff0000"
        assert params.secondary_color == "#00ff00"


# ─────────────────────────────────────────────────────────────────────────────
# Tests : _resolve_quality_mode (priorité utilisateur > .env > "test")
# ─────────────────────────────────────────────────────────────────────────────

class TestQualityResolution:
    """
    Vérifie la chaîne de priorité de la qualité vidéo :

        choix utilisateur  >  VIDEO_QUALITY_MODE (.env)  >  "test"

    Ces tests garantissent que la configuration par l'interface (Settings) est
    bien prioritaire sur la configuration serveur, et que la valeur par défaut
    reste « test » — sans jamais lever d'exception sur une valeur invalide.
    """

    QUALITY_MODES = {"test": {}, "low": {}, "medium": {}, "high": {}}

    def test_user_choice_has_priority_over_env(self):
        """Un mode utilisateur valide doit gagner sur la valeur .env."""
        mode, source = _resolve_quality_mode("high", self.QUALITY_MODES, "low")
        assert mode == "high"
        assert source == "user"

    def test_default_is_test_without_user_nor_env(self):
        """Sans choix utilisateur ni .env, le mode par défaut est « test »."""
        mode, source = _resolve_quality_mode(None, self.QUALITY_MODES, None)
        assert mode == "test"
        assert source == "default"

    def test_env_used_when_no_user_choice(self):
        """Sans choix utilisateur, la valeur .env est appliquée."""
        mode, source = _resolve_quality_mode(None, self.QUALITY_MODES, "medium")
        assert mode == "medium"
        assert source == "env"

    def test_empty_env_falls_back_to_test(self):
        """Une variable .env vide retombe sur « test »."""
        mode, source = _resolve_quality_mode(None, self.QUALITY_MODES, "")
        assert mode == "test"
        assert source == "default"

    def test_invalid_user_choice_falls_back_to_env(self):
        """Un mode utilisateur invalide ne bloque pas : repli sur .env."""
        mode, source = _resolve_quality_mode("ultra", self.QUALITY_MODES, "low")
        assert mode == "low"
        assert source == "user-env-fallback"

    def test_invalid_user_and_invalid_env_falls_back_to_test(self):
        """Mode utilisateur ET .env invalides → repli sûr sur « test »."""
        mode, source = _resolve_quality_mode("ultra", self.QUALITY_MODES, "mega")
        assert mode == "test"
        assert source == "default"

    def test_resolution_is_case_insensitive(self):
        """La comparaison des modes ignore la casse."""
        mode, _ = _resolve_quality_mode("HIGH", self.QUALITY_MODES, None)
        assert mode == "high"
        mode, _ = _resolve_quality_mode(None, self.QUALITY_MODES, "Medium")
        assert mode == "medium"

    def test_returns_mode_present_in_quality_modes(self):
        """Le mode retourné doit toujours exister dans QUALITY_MODES."""
        for requested in (None, "test", "low", "medium", "high", "invalid"):
            mode, _ = _resolve_quality_mode(requested, self.QUALITY_MODES, None)
            assert mode in self.QUALITY_MODES

    def test_params_quality_mode_defaults_to_none(self):
        """Sans injection, VideoCompositionParams.quality_mode vaut None."""
        params = make_valid_params()
        assert params.quality_mode is None

    def test_params_accepts_user_quality(self):
        """La qualité utilisateur peut être injectée dans les paramètres."""
        params = make_valid_params(quality_mode="high")
        assert params.quality_mode == "high"

    def test_composer_exposes_all_presets(self):
        """Le compositeur doit exposer les 4 presets, test inclus."""
        assert set(VideoComposer.QUALITY_MODES) == {"test", "low", "medium", "high"}


# ─────────────────────────────────────────────────────────────────────────────
# Tests : zones réservées (safe-zones) — anti-chevauchement
# ─────────────────────────────────────────────────────────────────────────────

class TestLayoutZones:
    """Vérifie le modèle de zones réservées (en-tête / sous-titres / logo)."""

    def test_profile_detection_classifies_all_formats(self):
        """Portrait, carré et paysage doivent être correctement classés."""
        assert VideoComposer._layout_profile(1080, 1920) == "portrait"
        assert VideoComposer._layout_profile(1920, 1080) == "landscape"
        assert VideoComposer._layout_profile(1080, 1080) == "square"

    def test_square_detection_survives_reduced_resolutions(self):
        """Le carré 1:1 reste détecté après application du scale de qualité."""
        for scale in (0.25, 0.5, 0.75, 1.0):
            w = int(1080 * scale)
            h = int(1080 * scale)
            assert VideoComposer._layout_profile(w, h) == "square", (
                f"Le format carré doit être détecté à l'échelle {scale}"
            )

    def test_zones_are_disjoint_for_every_profile(self):
        """Les bandes en-tête et sous-titres ne se chevauchent jamais."""
        for profile, z in VideoComposer.LAYOUT_ZONES.items():
            assert z["header_top"] < z["header_bottom"] < z["subtitle_top"] < z["subtitle_bottom"], (
                f"Zones non disjointes pour le profil {profile}: {z}"
            )

    def test_shared_wave_logo_band_is_ordered_and_disjoint(self):
        """L'onde et le logo partagent une bande basse commune."""
        chain = (
            "band_top",
            "header_top",
            "header_bottom",
            "subtitle_top",
            "subtitle_bottom",
            "wave_top",
            "wave_bottom",
            "band_bottom",
        )
        for profile, z in VideoComposer.LAYOUT_ZONES.items():
            for key in chain:
                assert key in z, f"Bande manquante '{key}' pour {profile}"
            for lower, upper in zip(chain, chain[1:]):
                assert z[lower] <= z[upper], (
                    f"Bandes désordonnées pour {profile}: "
                    f"{lower}={z[lower]} > {upper}={z[upper]}"
                )
            assert z["logo_top"] == z["wave_top"], profile
            assert z["logo_bottom"] == z["wave_bottom"], profile
            assert z["header_bottom"] < z["subtitle_top"], profile
            assert z["subtitle_bottom"] < z["wave_top"], profile

    def test_wave_and_logo_have_reserved_height_and_gap(self):
        """La bande commune et la marge horizontale sont non nulles."""
        for profile, z in VideoComposer.LAYOUT_ZONES.items():
            assert z["wave_bottom"] - z["wave_top"] > 0, profile
            assert z["logo_bottom"] - z["logo_top"] > 0, profile
        assert VideoComposer.WAVE_LOGO_GAP_RATIO > 0
        assert VideoComposer.WAVE_LOGO_GAP_MIN_PX > 0

    def test_wave_is_centered_before_logo_for_every_format(self):
        """L'onde est centrée dans l'espace libre avant le logo."""
        composer = VideoComposer()
        formats = (
            (1080, 1920, "TikTok"),
            (1080, 1080, "Facebook"),
            (1920, 1080, "LinkedIn"),
            (1920, 1080, "YouTube"),
        )
        for width, height, platform in formats:
            geometry = composer._wave_geometry(width, height, platform)
            area_center = (geometry["area_left"] + geometry["area_right"]) / 2
            wave_center = geometry["x"] + geometry["width"] / 2
            assert abs(wave_center - area_center) <= 1, platform
            assert geometry["x"] >= geometry["area_left"], platform
            assert geometry["x"] + geometry["width"] <= geometry["area_right"], platform
            assert geometry["gap"] >= composer.WAVE_LOGO_GAP_MIN_PX, platform

    def test_wave_and_subtitles_use_disjoint_vertical_bands(self):
        """La borne onde/logo reste strictement après la zone sous-titres."""
        for profile, zones in VideoComposer.LAYOUT_ZONES.items():
            assert zones["subtitle_bottom"] <= zones["wave_top"], profile

    def test_bottom_margin_is_respected(self):
        """Aucun élément ne descend sous la marge basse du format."""
        for profile, z in VideoComposer.LAYOUT_ZONES.items():
            assert z["logo_bottom"] <= z["band_bottom"] + 1e-9, profile

    def test_zones_stay_within_frame(self):
        """Aucune zone ne dépasse les bornes [0, 1] de la hauteur."""
        for profile, z in VideoComposer.LAYOUT_ZONES.items():
            assert 0.0 < z["header_top"] < 1.0, profile
            assert 0.0 < z["subtitle_bottom"] < 1.0, profile
            assert 0.0 < z["wave_top"] < 1.0, profile
            assert 0.0 < z["logo_top"] < 1.0, profile
            assert z["band_bottom"] <= 1.0, profile


class TestYouTubeLayoutProfile:
    """YouTube doit disposer de son propre profil (coordonnées non tronquées)."""

    def test_youtube_gets_a_dedicated_zone_profile(self):
        """Seul YouTube active le profil dédié ; LinkedIn reste en paysage."""
        assert VideoComposer._zones_profile(1920, 1080, "YouTube") == "youtube"
        assert VideoComposer._zones_profile(1920, 1080, "youtube") == "youtube"
        assert VideoComposer._zones_profile(1920, 1080, "LinkedIn") == "landscape"
        assert VideoComposer._zones_profile(1920, 1080, None) == "landscape"
        # Le profil dédié reste réservé au 16:9 paysage.
        assert VideoComposer._zones_profile(1080, 1920, "YouTube") == "portrait"

    def test_youtube_header_is_smaller_and_company_band_is_larger(self):
        """L'en-tête YouTube est plus compact et laisse plus de place au contact."""
        landscape = VideoComposer.LAYOUT_ZONES["landscape"]
        youtube = VideoComposer.LAYOUT_ZONES["youtube"]
        assert youtube["header_bottom"] > landscape["header_bottom"]
        assert youtube["subtitle_top"] > landscape["subtitle_top"]
        assert youtube["header_top"] < landscape["header_top"]

    def test_youtube_allows_more_company_lines_than_default(self):
        """YouTube ne tronque pas les coordonnées à 4 lignes."""
        assert VideoComposer.MAX_INFO_LINES_BY_PROFILE["youtube"] > VideoComposer.MAX_INFO_LINES

    def test_long_contact_block_fits_within_youtube_header_zone(self):
        """Le bloc complet de coordonnées tient dans la zone en-tête YouTube."""
        composer = VideoComposer()
        _, header_bottom = composer._build_branding_overlay_ex(
            width=1920,
            height=1080,
            logo_url=None,
            title="Optimisez la gestion de votre entreprise",
            branding_data={
                "company_name": "Megasoft",
                "tagline": "Amour Justice et Intégrité",
                "website": "https://megasoft.example.com",
                "email": "contact@megasoft.example.com",
                "phone": "+237 600 000 000",
                "secondary_phone": "+237 611 111 111",
                "address": "Douala, Cameroun",
            },
            platform="YouTube",
        )
        ceiling = int(1080 * VideoComposer.LAYOUT_ZONES["youtube"]["header_bottom"])
        assert header_bottom <= ceiling, (
            f"L'en-tête YouTube dépasse sa zone : {header_bottom} > {ceiling}"
        )

    def test_all_formats_use_available_branding_space(self):
        """Portrait, carré et paysage exploitent l'espace libre de leur en-tête."""
        for profile in ("portrait", "square", "landscape", "youtube"):
            assert VideoComposer._max_info_lines(profile) >= 7, profile
        # Le garde-fou par défaut reste inchangé pour un profil inconnu.
        assert (
            VideoComposer._max_info_lines("inconnu")
            == VideoComposer.MAX_INFO_LINES
        )

    def test_full_contact_block_stays_within_header_zone_for_all_formats(self):
        """Le bloc entreprise complet tient dans la zone d'en-tête de chaque format."""
        composer = VideoComposer()
        branding = {
            "company_name": "Megasoft Cameroun Entreprise Specialisee",
            "tagline": "Amour Justice et Integrite pour tous",
            "website": "https://megasoft.example.com",
            "email": "contact@megasoft.example.com",
            "phone": "+237 600 000 000",
            "secondary_phone": "+237 611 111 111",
            "address": "Douala, Cameroun",
        }
        for w, h, platform in (
            (1080, 1920, None),
            (1080, 1080, "Facebook"),
            (1920, 1080, "LinkedIn"),
            (1920, 1080, "YouTube"),
        ):
            _, header_bottom = composer._build_branding_overlay_ex(
                width=w,
                height=h,
                logo_url=None,
                title="Optimisez la gestion de votre entreprise",
                branding_data=branding,
                platform=platform,
            )
            profile = VideoComposer._zones_profile(w, h, platform)
            ceiling = int(h * VideoComposer.LAYOUT_ZONES[profile]["header_bottom"])
            assert header_bottom <= ceiling, (
                f"En-tête débordant pour {w}x{h} ({profile}) : "
                f"{header_bottom} > {ceiling}"
            )


class TestHeaderMeasurement:
    """_build_branding_overlay_ex doit retourner le bas réel de l'en-tête."""

    def test_returns_header_bottom_within_header_zone(self):
        """
        Avec un titre court, le bas mesuré de l'en-tête doit rester dans la
        zone en-tête du format concerné (pas de débordement sur les sous-titres).
        """
        composer = VideoComposer()
        clip, header_bottom = composer._build_branding_overlay_ex(
            width=1080,
            height=1080,
            logo_url=None,
            title="Court",
            branding_data={"company_name": "Megasoft"},
        )

        assert clip is not None
        zones = VideoComposer.LAYOUT_ZONES["square"]
        assert header_bottom <= int(1080 * zones["header_bottom"]), (
            "Le bas de l'en-tête ne doit pas franchir la zone réservée"
        )

    def test_long_title_does_not_overflow_header_zone(self):
        """
        Un titre très long (plusieurs lignes) doit être réduit jusqu'à tenir
        entièrement dans la zone en-tête, pour tous les formats.
        """
        composer = VideoComposer()
        long_title = (
            "FORMATION MANAGEMENT COMMERCIAL ET STRATEGIE DE DEVELOPPEMENT "
            "DES VENTES POUR ENTREPRISES"
        )
        for (w, h) in ((1080, 1920), (1080, 1080), (1920, 1080)):
            _, header_bottom = composer._build_branding_overlay_ex(
                width=w,
                height=h,
                logo_url=None,
                title=long_title,
                branding_data={
                    "company_name": "Megasoft",
                    "tagline": "Amour Justice et Intégrité",
                    "website": "https://megasoft.example.com",
                    "email": "contact@megasoft.example.com",
                    "phone": "+237 600 000 000",
                    "secondary_phone": "+237 611 111 111",
                    "address": "Douala, Cameroun",
                },
            )
            profile = VideoComposer._layout_profile(w, h)
            ceiling = int(h * VideoComposer.LAYOUT_ZONES[profile]["header_bottom"])
            assert header_bottom <= ceiling, (
                f"En-tête débordant pour {w}x{h} ({profile}) : "
                f"{header_bottom} > {ceiling}"
            )

    def test_wrapper_returns_clip_for_legacy_callers(self):
        """_build_branding_overlay (historique) retourne un simple clip."""
        composer = VideoComposer()
        clip = composer._build_branding_overlay(1080, 1920, logo_url=None)
        assert clip is not None


class TestSubtitleSafeZones:
    """Les sous-titres doivent être ancrés sous le bas réel de l'en-tête."""

    def _record_subtitle_positions(
        self, composer, width, height, header_bottom, platform=None
    ):
        """Exécute _build_text_layer et capture la position verticale des clips."""
        created = []

        def make_recording_clip(*args, **kwargs):
            clip = _make_clip_mock("RecordedSubtitle")
            clip.set_position.side_effect = (
                lambda value: setattr(clip, "recorded_position", value) or clip
            )
            clip.set_start.return_value = clip
            clip.set_duration.return_value = clip
            created.append(clip)
            return clip

        with patch(
            "app.services.video_composer.ImageClip",
            side_effect=make_recording_clip,
        ):
            composer._build_text_layer(
                width=width,
                height=height,
                script_segments=["Bonjour le monde"],
                timings=[
                    {"word": "Bonjour", "offset_ms": 0, "duration_ms": 300},
                    {"word": "le", "offset_ms": 300, "duration_ms": 200},
                    {"word": "monde", "offset_ms": 500, "duration_ms": 300},
                ],
                font_path=None,
                audio_duration_ms=5000,
                header_bottom=header_bottom,
                platform=platform,
            )
        return created

    @staticmethod
    def _sub_y(created):
        """Extrait l'ordonnée du premier clip de sous-titre enregistré."""
        position = created[0].recorded_position
        return position[1] if isinstance(position, tuple) else position

    def test_subtitles_start_below_header_bottom(self):
        """
        Pour un bas de header mesuré, l'ordonnée des sous-titres doit être
        strictement supérieure à ce bas (donc en dessous visuellement).
        """
        composer = VideoComposer()
        height = 1080
        header_bottom = int(height * 0.30)

        created = self._record_subtitle_positions(
            composer, 1080, height, header_bottom
        )
        assert created, "Au moins un clip de sous-titre doit être créé"

        position = created[0].recorded_position
        sub_y = position[1] if isinstance(position, tuple) else position
        assert sub_y > header_bottom, (
            f"Les sous-titres ({sub_y}) doivent démarrer sous le header "
            f"({header_bottom})"
        )

    def test_subtitles_confined_within_reserved_zone(self):
        """Le bloc de sous-titres reste dans la zone réservée du format."""
        composer = VideoComposer()
        width, height = 1080, 1920
        created = self._record_subtitle_positions(composer, width, height, None)

        assert created
        zones = VideoComposer.LAYOUT_ZONES["portrait"]
        sub_y = self._sub_y(created)
        assert sub_y >= int(height * zones["subtitle_top"]) - 1
        assert sub_y <= int(height * zones["subtitle_bottom"])

    def test_subtitles_never_reach_wave_band_for_any_format(self):
        """
        Invariant fort : pour chaque format, les sous-titres restent au-dessus
        de la bande de l'onde sonore, y compris lorsqu'un bas de header très
        grand est fourni (clamp du garde-fou). C'est ce qui empêche la
        superposition des sous-titres et de l'onde observée sur TikTok/Facebook.
        """
        composer = VideoComposer()
        for w, h, platform in (
            (1080, 1920, None),
            (1080, 1080, "Facebook"),
            (1920, 1080, "LinkedIn"),
            (1920, 1080, "YouTube"),
        ):
            profile = VideoComposer._zones_profile(w, h, platform)
            zones = VideoComposer.LAYOUT_ZONES[profile]
            wave_top = int(h * zones["wave_top"])

            created = self._record_subtitle_positions(
                composer, w, h, header_bottom=int(h * 0.95), platform=platform
            )
            assert created, f"Aucun clip de sous-titre pour {profile}"
            sub_y = self._sub_y(created)
            assert sub_y < wave_top, (
                f"Sous-titres dans la bande onde pour {profile}: "
                f"{sub_y} >= {wave_top}"
            )

    def test_subtitles_start_below_header_for_all_formats(self):
        """Pour chaque format, les sous-titres démarrent sous le header réel."""
        composer = VideoComposer()
        for w, h, platform in (
            (1080, 1920, None),
            (1080, 1080, "Facebook"),
            (1920, 1080, "LinkedIn"),
            (1920, 1080, "YouTube"),
        ):
            header_bottom = int(h * 0.25)
            created = self._record_subtitle_positions(
                composer, w, h, header_bottom=header_bottom, platform=platform
            )
            assert created
            sub_y = self._sub_y(created)
            profile = VideoComposer._zones_profile(w, h, platform)
            assert sub_y > header_bottom, (
                f"Sous-titres ({sub_y}) au-dessus du header ({header_bottom}) "
                f"pour {profile}"
            )


class TestHeaderLayoutIsProportional:
    """Les incréments d'en-tête doivent être proportionnels à la largeur.

    NOTE : ces tests ne peuvent pas mesurer le débordement vertical réel, car le
    stub PIL des tests renvoie une hauteur de texte FIXE (20 px) indépendante du
    corps de police — il neutralise par construction la proportionnalité. La
    vérification empirique « aucun clamp sur 4 formats × 4 échelles » est donc
    assurée par ``Backend/scripts/validate_multi_format_layout.py`` (rendu réel
    avec Pillow), qui échoue explicitement si un clamp survient.

    Ici, on verrouille la règle de conception : les profils exploitables (low,
    medium, high) doivent tous offrir une bande d'en-tête suffisante pour un
    titre long accompagné du bloc complet de coordonnées.
    """

    def test_header_bands_leave_room_for_full_contact_block(self):
        """Chaque profil réserve une bande d'en-tête ≥ 30 % de la hauteur.

        C'est la condition nécessaire pour qu'un titre long et le bloc complet
        des coordonnées (7 champs) tiennent sans clamp — le contenu mesuré
        culminant à ≈ 0,37 de la hauteur pour un profil paysage.
        """
        for profile, zones in VideoComposer.LAYOUT_ZONES.items():
            header_band = zones["header_bottom"] - zones["header_top"]
            assert header_band >= 0.30, (
                f"Bande d'en-tête trop courte pour {profile} : {header_band:.3f}"
            )

    def test_header_band_never_overlaps_subtitle_band(self):
        """L'en-tête et les sous-titres restent strictement disjoints."""
        for profile, zones in VideoComposer.LAYOUT_ZONES.items():
            assert zones["header_bottom"] < zones["subtitle_top"], profile
