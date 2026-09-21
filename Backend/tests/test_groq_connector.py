"""Tests du connecteur Groq — modèle principal et exclusion de Compound Mini."""

from app.connectors.ai.groq_connector import (
    DEFAULT_GROQ_MODEL,
    groq_model_candidates,
)


def test_groq_candidates_exclude_compound_mini():
    names = groq_model_candidates("llama-3.3-70b-versatile")
    assert "groq/compound-mini" not in names
    assert "compound-mini" not in names
    assert names[0] == "llama-3.3-70b-versatile"


def test_deprecated_primary_is_replaced():
    names = groq_model_candidates("groq/compound-mini")
    assert names[0] == DEFAULT_GROQ_MODEL
    assert all("compound" not in n.lower() for n in names)
