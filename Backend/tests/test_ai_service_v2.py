"""
Tests unitaires pour AIServiceV2 (Backend/app/services/ai_service_v2.py).

Couvre les 5 cas de test définis dans la tâche 6.6 :
  1. Mock Gemini succès → provider_used = "gemini"
  2. Mock Gemini échec + mock Groq succès → provider_used = "groq"
  3. Mock Gemini + Groq échec + mock Ollama succès → provider_used = "ollama"
  4. publication_type = "video" → script et legende non-nuls/non-vides
  5. publication_type = "message_linkedin" → message_linkedin non-nul/non-vide

Requirements: 4.2, 4.3, 4.5
"""

import asyncio
import json
import sys
import types

import pytest
from unittest.mock import AsyncMock, MagicMock

# ------------------------------------------------------------------
# Stub des modules optionnels non installés dans l'environnement de test
# (même pattern que test_pipeline_v2_properties.py)
# ------------------------------------------------------------------

def _stub(full_name: str) -> None:
    """Insère un stub vide dans sys.modules si le module est absent."""
    if full_name not in sys.modules:
        mod = types.ModuleType(full_name)
        sys.modules[full_name] = mod
        if "." in full_name:
            parent_name, attr = full_name.rsplit(".", 1)
            parent = sys.modules.get(parent_name)
            if parent is not None:
                setattr(parent, attr, mod)


_stub("google.generativeai")
_stub("groq")

# ------------------------------------------------------------------
# Imports des modules sous test (après stubs)
# ------------------------------------------------------------------

from app.services.ai_service_v2 import AIServiceV2, GenerationResult  # noqa: E402
from app.core.exceptions import AIProviderError  # noqa: E402


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _run(coro):
    """Exécute une coroutine dans un event loop isolé."""
    return asyncio.run(coro)


def _make_service(providers: list) -> AIServiceV2:
    """
    Crée un AIServiceV2 en contournant __init__ et en injectant
    directement la liste de providers mockés.
    """
    service = object.__new__(AIServiceV2)
    service._providers = providers
    return service


def _provider_ok(class_name: str, response_text: str) -> MagicMock:
    """Retourne un mock provider dont async_generate_text réussit."""
    mock = MagicMock()
    mock.__class__.__name__ = class_name
    mock.async_generate_text = AsyncMock(return_value=response_text)
    return mock


def _provider_fail(class_name: str) -> MagicMock:
    """Retourne un mock provider dont async_generate_text lève AIProviderError."""
    mock = MagicMock()
    mock.__class__.__name__ = class_name
    mock.async_generate_text = AsyncMock(
        side_effect=AIProviderError(f"Échec simulé de {class_name}", class_name)
    )
    return mock


# Réponses LLM structurées attendues par le parser de AIServiceV2
_VIDEO_RESPONSE = '{"script": "Test script content", "legende": "Test legend"}'
_LINKEDIN_RESPONSE = '{"message_linkedin": "Test LinkedIn message"}'


# ===========================================================================
# Test 1 — Mock Gemini succès → provider_used = "gemini"
# ===========================================================================

class TestGeminiSuccess:
    """Requirement 4.2 — Gemini disponible → utilisé en priorité."""

    def test_gemini_success_sets_provider_used_to_gemini(self):
        """
        Lorsque GeminiConnector réussit, le champ provider_used du résultat
        doit valoir "gemini".
        """
        providers = [
            _provider_ok("GeminiConnector", _VIDEO_RESPONSE),
        ]
        service = _make_service(providers)

        result = _run(service.generate("Prompt de test", "video"))

        assert isinstance(result, GenerationResult)
        assert result.provider_used == "gemini", (
            f"provider_used doit être 'gemini', obtenu : {result.provider_used!r}"
        )

    def test_gemini_success_does_not_call_other_providers(self):
        """
        Lorsque Gemini réussit, les providers suivants (Groq, Ollama) ne doivent
        pas être appelés.
        """
        gemini = _provider_ok("GeminiConnector", _VIDEO_RESPONSE)
        groq = _provider_ok("GroqConnector", _VIDEO_RESPONSE)
        ollama = _provider_ok("OllamaConnector", _VIDEO_RESPONSE)

        service = _make_service([gemini, groq, ollama])
        _run(service.generate("Prompt", "video"))

        gemini.async_generate_text.assert_called_once()
        groq.async_generate_text.assert_not_called()
        ollama.async_generate_text.assert_not_called()


# ===========================================================================
# Test 2 — Mock Gemini échec + mock Groq succès → provider_used = "groq"
# ===========================================================================

class TestGeminiFailGroqSuccess:
    """Requirement 4.2 — Fallback Gemini → Groq."""

    def test_gemini_fail_groq_success_sets_provider_used_to_groq(self):
        """
        Lorsque GeminiConnector échoue et GroqConnector réussit, provider_used
        doit valoir "groq".
        """
        providers = [
            _provider_fail("GeminiConnector"),
            _provider_ok("GroqConnector", _VIDEO_RESPONSE),
        ]
        service = _make_service(providers)

        result = _run(service.generate("Prompt de test", "video"))

        assert isinstance(result, GenerationResult)
        assert result.provider_used == "groq", (
            f"provider_used doit être 'groq', obtenu : {result.provider_used!r}"
        )

    def test_gemini_fail_groq_success_calls_both_providers(self):
        """
        Gemini doit avoir été appelé (et avoir échoué), Groq appelé ensuite.
        """
        gemini = _provider_fail("GeminiConnector")
        groq = _provider_ok("GroqConnector", _VIDEO_RESPONSE)

        service = _make_service([gemini, groq])
        _run(service.generate("Prompt", "video"))

        gemini.async_generate_text.assert_called_once()
        groq.async_generate_text.assert_called_once()


# ===========================================================================
# Test 3 — Mock Gemini + Groq échec + mock Ollama succès → provider_used = "ollama"
# ===========================================================================

class TestGeminiGroqFailOllamaSuccess:
    """Requirement 4.3 — Fallback Gemini → Groq → Ollama."""

    def test_gemini_groq_fail_ollama_success_sets_provider_used_to_ollama(self):
        """
        Lorsque Gemini et Groq échouent, Ollama réussit → provider_used = "ollama".
        """
        providers = [
            _provider_fail("GeminiConnector"),
            _provider_fail("GroqConnector"),
            _provider_ok("OllamaConnector", _VIDEO_RESPONSE),
        ]
        service = _make_service(providers)

        result = _run(service.generate("Prompt de test", "video"))

        assert isinstance(result, GenerationResult)
        assert result.provider_used == "ollama", (
            f"provider_used doit être 'ollama', obtenu : {result.provider_used!r}"
        )

    def test_all_three_providers_called_when_first_two_fail(self):
        """
        Les trois providers doivent être tentés dans l'ordre quand les deux premiers échouent.
        """
        gemini = _provider_fail("GeminiConnector")
        groq = _provider_fail("GroqConnector")
        ollama = _provider_ok("OllamaConnector", _VIDEO_RESPONSE)

        service = _make_service([gemini, groq, ollama])
        _run(service.generate("Prompt", "video"))

        gemini.async_generate_text.assert_called_once()
        groq.async_generate_text.assert_called_once()
        ollama.async_generate_text.assert_called_once()

    def test_all_providers_fail_raises_ai_provider_error(self):
        """
        Si tous les providers échouent, generate() doit lever AIProviderError.
        """
        providers = [
            _provider_fail("GeminiConnector"),
            _provider_fail("GroqConnector"),
            _provider_fail("OllamaConnector"),
        ]
        service = _make_service(providers)

        with pytest.raises(AIProviderError):
            _run(service.generate("Prompt", "video"))


# ===========================================================================
# Test 4 — publication_type = "video" → script et legende non-nuls/non-vides
# ===========================================================================

class TestVideoPublicationType:
    """Requirement 4.5 — Sortie vidéo : script et legende non-nuls."""

    def test_video_result_has_non_null_script_and_legende(self):
        """
        Pour publication_type='video', GenerationResult.script et .legende
        doivent être non-nuls et non-vides.
        """
        provider = _provider_ok("GeminiConnector", _VIDEO_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt vidéo", "video"))

        assert isinstance(result, GenerationResult)
        assert result.publication_type == "video"
        assert result.script is not None, "script ne doit pas être None pour une vidéo"
        assert result.script.strip() != "", "script ne doit pas être vide pour une vidéo"
        assert result.legende is not None, "legende ne doit pas être None pour une vidéo"
        assert result.legende.strip() != "", "legende ne doit pas être vide pour une vidéo"

    def test_video_result_message_linkedin_is_none(self):
        """
        Pour publication_type='video', message_linkedin doit être None.
        """
        provider = _provider_ok("GeminiConnector", _VIDEO_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt vidéo", "video"))

        assert result.message_linkedin is None, (
            f"message_linkedin doit être None pour 'video', obtenu : {result.message_linkedin!r}"
        )

    def test_video_result_script_contains_expected_content(self):
        """
        Le script retourné doit correspondre au contenu JSON parsé.
        """
        provider = _provider_ok("GeminiConnector", _VIDEO_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt vidéo", "video"))

        assert "Test script content" in result.script
        assert "Test legend" in result.legende


# ===========================================================================
# Test 5 — publication_type = "message_linkedin" → message_linkedin non-nul/non-vide
# ===========================================================================

class TestLinkedInPublicationType:
    """Requirement 4.5 — Sortie LinkedIn : message_linkedin non-nul."""

    def test_linkedin_result_has_non_null_message_linkedin(self):
        """
        Pour publication_type='message_linkedin', GenerationResult.message_linkedin
        doit être non-nul et non-vide.
        """
        provider = _provider_ok("GeminiConnector", _LINKEDIN_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt LinkedIn", "message_linkedin"))

        assert isinstance(result, GenerationResult)
        assert result.publication_type == "message_linkedin"
        assert result.message_linkedin is not None, (
            "message_linkedin ne doit pas être None pour 'message_linkedin'"
        )
        assert result.message_linkedin.strip() != "", (
            "message_linkedin ne doit pas être vide pour 'message_linkedin'"
        )

    def test_linkedin_result_script_and_legende_are_none(self):
        """
        Pour publication_type='message_linkedin', script et legende doivent être None.
        """
        provider = _provider_ok("GeminiConnector", _LINKEDIN_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt LinkedIn", "message_linkedin"))

        assert result.script is None, (
            f"script doit être None pour 'message_linkedin', obtenu : {result.script!r}"
        )
        assert result.legende is None, (
            f"legende doit être None pour 'message_linkedin', obtenu : {result.legende!r}"
        )

    def test_linkedin_result_message_contains_expected_content(self):
        """
        Le message LinkedIn retourné doit correspondre au contenu JSON parsé.
        """
        provider = _provider_ok("GeminiConnector", _LINKEDIN_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt LinkedIn", "message_linkedin"))

        assert "Test LinkedIn message" in result.message_linkedin

    def test_linkedin_via_fallback_provider_still_returns_message(self):
        """
        Même via un provider de fallback (Groq), le message_linkedin doit être
        non-nul pour publication_type='message_linkedin'.
        """
        providers = [
            _provider_fail("GeminiConnector"),
            _provider_ok("GroqConnector", _LINKEDIN_RESPONSE),
        ]
        service = _make_service(providers)

        result = _run(service.generate("Prompt LinkedIn via Groq", "message_linkedin"))

        assert result.provider_used == "groq"
        assert result.message_linkedin is not None
        assert result.message_linkedin.strip() != ""

    def test_linkedin_markdown_is_removed_from_json_message(self):
        """Le Markdown produit dans le JSON est supprimé avant publication."""
        response = json.dumps({
            "message_linkedin": (
                "**De 90 jours à 7 jours de transit**\n\n"
                "## Contexte client\n"
                "**Défi**\n"
                "- Une liste à nettoyer\n"
                "1. Un résultat en italique : *plus rapide*"
            )
        }, ensure_ascii=False)
        service = _make_service([_provider_ok("GeminiConnector", response)])

        result = _run(service.generate("Prompt LinkedIn", "message_linkedin"))

        assert result.message_linkedin == (
            "De 90 jours à 7 jours de transit\n\n"
            "Contexte client\n"
            "Défi\n"
            "Une liste à nettoyer\n"
            "Un résultat en italique : plus rapide"
        )
        assert "**" not in result.message_linkedin
        assert "##" not in result.message_linkedin

    def test_linkedin_markdown_is_removed_from_plain_text_fallback(self):
        """Le fallback texte brut est également normalisé."""
        raw_message = (
            "```text\n"
            "**Résultat** : __+35 %__\n"
            "> Une citation\n"
            "`appel à l'action`\n"
            "```"
        )
        service = _make_service([_provider_ok("GeminiConnector", raw_message)])

        result = _run(service.generate("Prompt LinkedIn", "message_linkedin"))

        assert result.message_linkedin == (
            "Résultat : +35 %\n"
            "Une citation\n"
            "appel à l'action"
        )
        assert "```" not in result.message_linkedin
        assert "__" not in result.message_linkedin


# ===========================================================================
# Test 6 — Découpage vidéo en scènes (nouveau format JSON des templates Excel)
# ===========================================================================

_SCENES_RESPONSE = (
    '{"scenes": ['
    '{"index": 1, "title": "Accroche", "narration": "Première narration."}, '
    '{"index": 2, "title": "Solution", "narration": "Deuxième narration."}'
    '], "legende": "Légende multi-scènes"}'
)
_BARE_SCENES_RESPONSE = (
    '[{"index": 1, "title": "Une", "narration": "Narration un."}, '
    '{"index": 2, "title": "Deux", "narration": "Narration deux."}]'
)


class TestVideoScenesParsing:
    """Non-régression : le mode Excel doit produire plusieurs scènes."""

    def test_scenes_json_returns_multiple_scenes(self):
        """
        Un objet JSON {"scenes": [...], "legende": ...} doit exposer le
        tableau de scènes (et non retomber sur une scène unique).
        """
        provider = _provider_ok("GeminiConnector", _SCENES_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt vidéo", "video"))

        assert result.scenes is not None
        assert len(result.scenes) == 2, (
            f"Le découpage doit contenir 2 scènes, obtenu : {len(result.scenes)}"
        )
        # Le champ script sérialise les scènes (tableau JSON) pour le pipeline Excel.
        serialized = json.loads(result.script)
        assert isinstance(serialized, list)
        assert len(serialized) == 2
        assert serialized[0]["narration"] == "Première narration."
        assert serialized[1]["narration"] == "Deuxième narration."
        assert result.legende == "Légende multi-scènes"

    def test_bare_scenes_array_is_accepted(self):
        """Un tableau nu de scènes (sortie LLM hors objet) est accepté."""
        provider = _provider_ok("GeminiConnector", _BARE_SCENES_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt vidéo", "video"))

        assert result.scenes is not None
        assert len(result.scenes) == 2
        assert "Narration un." in result.script
        assert "Narration deux." in result.script
        # Une légende de repli doit être générée automatiquement.
        assert result.legende is not None and result.legende.strip() != ""

    def test_legacy_script_legende_format_still_supported(self):
        """L'ancien format {"script", "legende"} reste rétrocompatible."""
        provider = _provider_ok("GeminiConnector", _VIDEO_RESPONSE)
        service = _make_service([provider])

        result = _run(service.generate("Prompt vidéo", "video"))

        assert result.scenes is None, (
            "L'ancien format mono-script ne doit pas produire de scènes"
        )
        assert "Test script content" in result.script
        assert "Test legend" in result.legende

    def test_truncated_youtube_payload_keeps_complete_scenes(self):
        """Une réponse coupée par la limite de tokens ne doit pas rester brute.

        Le JSON inachevé était stocké tel quel et s'affichait brut dans l'écran
        de revue : seules les scènes complètes doivent être conservées.
        """
        raw = (
            '{\n  "scenes": [\n'
            '    {"index": 1, "title": "Accroche", "narration": "Vous etes cadre experimente ?"},\n'
            '    {"index": 2, "title": "Plan de la video", "narration": "Voici le plan a suivre."},\n'
            '    {"index": 3, "title": "Probleme", "narration": "Aujourd hui les programmes rest'
        )
        service = _make_service([_provider_ok("GroqConnector", raw)])

        result = _run(service.generate("Prompt YouTube", "video"))

        assert result.scenes is not None
        assert len(result.scenes) == 2
        assert result.scenes[1]["title"] == "Plan de la video"
        serialized = json.loads(result.script)
        assert len(serialized) == 2
        assert "{" not in (result.legende or "")

    def test_python_dict_youtube_payload_is_parsed(self):
        """Groq / YouTube renvoient parfois un dict Python (quotes simples)."""
        raw = (
            "{\n"
            "  'scenes': [\n"
            "    {'index': 1, 'title': 'Accroche & Plan', "
            "'narration': 'Vous etes cadre experimente.'},\n"
            "    {'index': 2, 'title': 'Solution', "
            "'narration': 'CamerFlow structure votre production.'}\n"
            "  ],\n"
            "  'legende': 'Formation managers : passez de 90 jours a 7 jours.'\n"
            "}"
        )
        service = _make_service([_provider_ok("GroqConnector", raw)])

        result = _run(service.generate("Prompt YouTube", "video"))

        assert result.scenes is not None
        assert len(result.scenes) == 2
        assert result.scenes[0]["narration"] == "Vous etes cadre experimente."
        assert result.legende == "Formation managers : passez de 90 jours a 7 jours."
        assert "{" not in (result.legende or "")
        serialized = json.loads(result.script)
        assert serialized[0]["title"] == "Accroche & Plan"
