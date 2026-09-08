"""Régressions pour la séparation narration / publication."""

import json

import pytest

from app.services.video_script import narration_from_content, publication_caption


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


def test_publication_caption_uses_call_to_action_when_caption_is_absent():
    assert publication_caption({
        "appel_action": "Demandez une démonstration.",
        "hashtags_suggeres": "#Megasoft #Formation",
    }) == "Demandez une démonstration.\n\n#Megasoft #Formation"
