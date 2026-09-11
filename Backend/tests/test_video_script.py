"""Régressions pour la séparation narration / publication."""

import json

import pytest

from app.services.video_script import (
    fallback_legende,
    hashtags_from_terms,
    legende_caption_from_terms,
    merge_caption_hashtags,
    narration_from_content,
    publication_caption,
    publication_legende,
)


def test_narration_from_scenes_ignores_scene_titles():
    content = json.dumps([
        {"index": 1, "title": "#Marketing", "narration": "Découvrez cet outil."},
        {"index": 2, "title": "Solution", "narration": "Gagnez du temps chaque jour."},
    ])

    assert narration_from_content(content) == (
        "Découvrez cet outil.\nGagnez du temps chaque jour."
    )


def test_narration_rejects_publication_metadata_in_voiceover():
    with pytest.raises(ValueError, match="légende ou des hashtags"):
        narration_from_content(json.dumps([
            {"index": 1, "narration": "Découvrez cet outil. #SaaS"},
        ]))


def test_publication_caption_keeps_caption_and_hashtags_outside_narration():
    assert publication_caption({
        "caption": "Une solution simple.",
        "hashtags_suggeres": ["#SaaS", "#Productivité"],
    }) == "Une solution simple.\n\n#SaaS #Productivité"


def test_publication_caption_never_uses_call_to_action_as_legend():
    """Le CTA ne doit jamais être publié à la place de la légende.

    La légende est le message publié avec le post ; elle provient de l'IA.
    L'appel à l'action ne peut donc pas servir de repli.
    """
    caption = publication_caption({
        "appel_action": "Demandez une démonstration.",
        "cta": "Contactez-nous dès maintenant.",
        "hashtags_suggeres": "#Megasoft #Formation",
    })
    assert "Demandez une démonstration." not in caption
    assert "Contactez-nous" not in caption
    assert caption == "#Megasoft #Formation"
    assert legende_caption_from_terms({
        "appel_action": "Demandez une démonstration.",
    }) == ""


def test_publication_caption_uses_ai_legend_with_hashtags():
    caption = publication_caption({
        "legende": "Découvrez une solution simple pour digitaliser votre PME.",
        "hashtags_suggeres": "#Megasoft #TransformationDigitale",
    })
    assert caption == (
        "Découvrez une solution simple pour digitaliser votre PME.\n\n"
        "#Megasoft #TransformationDigitale"
    )
    assert hashtags_from_terms({
        "hashtags_suggeres": ["#Megasoft", "#Formation"],
    }) == "#Megasoft #Formation"
    assert merge_caption_hashtags("Texte", "") == "Texte"
    assert merge_caption_hashtags("", "#Tag") == "#Tag"


def test_publication_legende_falls_back_to_source_without_ai_legend():
    """Sans légende IA, la légende provient de la narration, jamais du CTA."""
    narration = (
        "La transformation digitale est un levier de croissance pour les PME. "
        "Nos experts vous accompagnent pas à pas dans cette transition."
    )
    legende = publication_legende(
        {"appel_action": "Contactez-nous vite !"},
        source=narration,
    )
    assert legende
    assert "Contactez-nous" not in legende
    assert legende.startswith("La transformation digitale")

    assert fallback_legende("") == ""
    assert fallback_legende("Un texte court.") == "Un texte court."


def test_publication_legende_prefers_ai_legend_over_fallback():
    legende = publication_legende(
        {"legende": "Une légende rédigée par l'IA."},
        source="Narration qui ne doit pas être utilisée.",
    )
    assert legende == "Une légende rédigée par l'IA."
