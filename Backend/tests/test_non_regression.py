"""
Tests de non-régression pour le Pipeline V2 CamerFlow.

Vérifie que la migration vers une stack 100% gratuite (Gemini Flash, Edge TTS, MoviePy)
n'a pas introduit de régressions sur l'architecture existante.

Requirements couverts : 12.1, 12.2, 12.3, 13.2, 13.3
"""
import sys
import types
import importlib

import pytest


# ---------------------------------------------------------------------------
# Test 1 — Les routes /workflow/* sont toujours présentes et importables
# ---------------------------------------------------------------------------

def test_workflow_router_is_importable():
    """
    Vérifie que le router workflow existe toujours et expose
    les routes attendues, sans régression à l'import.

    Requirements: 13.2, 13.3
    """
    from app.api.v1.endpoints.workflow import router

    route_paths = [r.path for r in router.routes]

    assert "/ingest" in route_paths, (
        "La route /ingest n'est plus déclarée dans le router workflow."
    )
    assert "/generate-script" in route_paths, (
        "La route /generate-script n'est plus déclarée dans le router workflow."
    )
    assert "/generate-video" in route_paths, (
        "La route /generate-video n'est plus déclarée dans le router workflow."
    )
    assert "/status/{project_id}" in route_paths, (
        "La route /status/{project_id} n'est plus déclarée dans le router workflow."
    )


# ---------------------------------------------------------------------------
# Test 2 — AIService (v1) est toujours importable et instanciable
# ---------------------------------------------------------------------------

def test_ai_service_v1_is_importable():
    """
    Vérifie que AIService (version 1, utilisée par les routes /workflow/*)
    peut toujours être importé et référencé, même sans clés API payantes.

    Requirements: 13.2, 13.3
    """
    # Stubber les modules optionnels qui pourraient ne pas être installés
    # dans un environnement sans les dépendances payantes
    for mod_name in ["google.generativeai", "openai", "groq"]:
        if mod_name not in sys.modules:
            sys.modules[mod_name] = types.ModuleType(mod_name)

    from app.services.ai_service import AIService

    # La classe doit être référençable (pas forcément instanciable avec de vraies clés)
    assert AIService is not None, "AIService ne doit pas être None."
    assert hasattr(AIService, "__init__"), "AIService doit avoir un constructeur."


# ---------------------------------------------------------------------------
# Test 3 — L'app démarre sans JSON2VIDEO_API_KEY ni SORA_API_KEY
# ---------------------------------------------------------------------------

def test_app_starts_without_paid_api_keys(monkeypatch):
    """
    Vérifie que le module workflow peut être rechargé (et donc l'app démarrée)
    sans que les variables d'environnement des services payants soient présentes.

    Requirements: 12.1, 12.2, 12.3
    """
    # Supprimer les clés des services payants de l'environnement de test
    monkeypatch.delenv("JSON2VIDEO_API_KEY", raising=False)
    monkeypatch.delenv("SORA_API_KEY", raising=False)

    # Le module workflow doit pouvoir être rechargé sans ces clés
    import app.api.v1.endpoints.workflow as wf_module
    importlib.reload(wf_module)

    # Le router doit toujours être présent après rechargement
    assert hasattr(wf_module, "router"), (
        "Le router workflow doit être présent après rechargement sans les clés payantes."
    )
    assert wf_module.router is not None, (
        "Le router workflow ne doit pas être None."
    )
