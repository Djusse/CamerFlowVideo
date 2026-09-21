"""Le parcours manuel doit envoyer à l'IA les prompts de la page /templates.

Les grilles de termes du SourceAnalyzer et les variables des templates
n'emploient pas le même vocabulaire (« nom_service » contre « nom_produit »).
Sans correspondance, le bloc de données du prompt partait vide pour toutes les
catégories autres que LOGICIEL : l'IA inventait alors le contenu.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.services.prompt_template_service import PromptTemplateService
from app.services.script_generation.template_prompt import build_manual_script_prompt
from app.services.source_analyzer import CATEGORY_FIELD_DEFINITIONS


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    PromptTemplateService().seed_defaults(session)
    try:
        yield session
    finally:
        session.close()


def _terms_for(category: str) -> dict:
    """Simule une extraction complète : chaque champ de la grille est rempli."""
    definition = CATEGORY_FIELD_DEFINITIONS[category]
    return {
        field["key"]: f"valeur-{field['key']}"
        for field in definition["mandatory"] + definition["optional"]
    }


@pytest.mark.parametrize(
    "category,platform",
    [
        ("LOGICIEL", "TIKTOK"),
        ("FORMATION", "YOUTUBE"),
        ("SERVICE", "LINKEDIN"),
        ("PRODUIT", "FACEBOOK"),
    ],
)
def test_prompt_comes_from_templates_and_is_fully_injected(db, category, platform, caplog):
    prompt = build_manual_script_prompt(
        db,
        {
            "category": category,
            "platforms": [platform],
            "publication_type": "video",
            "duration_target_sec": 30,
            "extracted_terms": _terms_for(category),
        },
        "Texte source du document importé.",
    )

    assert prompt is not None
    # Le corps provient bien d'un template de /templates.
    assert "Format de sortie obligatoire" in prompt
    assert "{{" not in prompt
    # Aucune variable du template ne reste sans valeur.
    warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert not [w for w in warnings if "variables sans valeur" in w], warnings


def test_service_terms_feed_the_software_template(db):
    prompt = build_manual_script_prompt(
        db,
        {
            "category": "SERVICE",
            "platforms": ["LINKEDIN"],
            "publication_type": "video",
            "duration_target_sec": 30,
            "extracted_terms": {
                "nom_service": "Audit Vidéo Growth",
                "expertise": "Stratégie de contenu B2B",
                "resultat_client": "20 leads qualifiés par mois",
                "probleme": "Aucune visibilité sur les campagnes",
                "cta": "Demandez votre audit",
            },
        },
        "Texte source.",
    )

    assert prompt is not None
    assert "Logiciel : Audit Vidéo Growth" in prompt
    assert "Solution proposée : Stratégie de contenu B2B" in prompt
    assert "Bénéfice principal : 20 leads qualifiés par mois" in prompt
    assert "Problème rencontré : Aucune visibilité sur les campagnes" in prompt


def test_formation_promise_feeds_the_transformation_variable(db):
    prompt = build_manual_script_prompt(
        db,
        {
            "category": "FORMATION",
            "platforms": ["YOUTUBE"],
            "publication_type": "video",
            "duration_target_sec": 60,
            "extracted_terms": {
                "nom_formation": "Gestion de projets F4",
                "promesse": "Piloter un projet sans dérapage",
                "formateur": "Consultants Megasoft",
                "probleme": "Des délais qui glissent",
                "cta": "Réservez votre place",
            },
        },
        "Texte source.",
    )

    assert prompt is not None
    assert "Formation : Gestion de projets F4" in prompt
    assert "Transformation attendue : Piloter un projet sans dérapage" in prompt
    assert "Formateur : Consultants Megasoft" in prompt
    assert "Problème ou frustration : Des délais qui glissent" in prompt


def test_product_problem_key_lands_on_the_template_variable(db):
    prompt = build_manual_script_prompt(
        db,
        {
            "category": "PRODUIT",
            "platforms": ["FACEBOOK"],
            "publication_type": "video",
            "duration_target_sec": 15,
            "extracted_terms": {
                "nom_produit": "Micro Sans Fil Pro",
                "probleme_resolu": "Mauvais son en tournage",
                "caracteristique_cle": "Réduction de bruit active",
                "cta": "Commandez le vôtre",
            },
        },
        "Texte source.",
    )

    assert prompt is not None
    assert "Problème rencontré : Mauvais son en tournage" in prompt
    assert "Solution proposée : Réduction de bruit active" in prompt


def test_direct_key_is_not_overwritten_by_an_alias(db):
    """Une valeur explicite prime sur la retombée d'une autre clé."""
    prompt = build_manual_script_prompt(
        db,
        {
            "category": "PRODUIT",
            "platforms": ["FACEBOOK"],
            "publication_type": "video",
            "duration_target_sec": 15,
            "extracted_terms": {
                "nom_produit": "Micro Sans Fil Pro",
                "probleme": "Formulation retenue",
                "probleme_resolu": "Formulation de la grille",
                "cta": "Commandez",
            },
        },
        "Texte source.",
    )

    assert prompt is not None
    assert "Problème rencontré : Formulation retenue" in prompt


@pytest.mark.parametrize(
    "generator_path",
    [
        "app.services.script_generation.gemini.GeminiScriptGenerator",
        "app.services.script_generation.groq.GroqScriptGenerator",
    ],
)
def test_generators_keep_user_notes_with_the_template(db, generator_path):
    """Le template ne doit pas effacer les consignes ni l'anti-répétition."""
    import asyncio
    import importlib

    module_name, class_name = generator_path.rsplit(".", 1)
    generator = object.__new__(getattr(importlib.import_module(module_name), class_name))

    captured: dict[str, str] = {}

    class _Connector:
        async def async_generate_text(self, prompt: str, system_prompt: str = "") -> str:
            captured["prompt"] = prompt
            return '[{"index": 1, "title": "Accroche", "narration": "Texte."}]'

    generator.connector = _Connector()

    asyncio.run(
        generator.generate_script(
            "Texte source.",
            {
                "category": "LOGICIEL",
                "platforms": ["TIKTOK"],
                "publication_type": "video",
                "duration_target_sec": 15,
                "extracted_terms": {"nom_produit": "CamerFlow"},
                "user_notes": "Insiste sur la conformité OHADA",
                "previous_scripts": ['[{"narration": "Version précédente."}]'],
                "db": db,
            },
        )
    )

    prompt = captured["prompt"]
    assert "Format de sortie obligatoire" in prompt, "le template doit être utilisé"
    assert "Insiste sur la conformité OHADA" in prompt
    assert "Version précédente." in prompt


def test_generators_read_the_object_format_of_the_templates(db):
    """Le format imposé par /templates est un objet, pas un tableau.

    Une légende contenant un crochet cassait l'extraction par regex : la réponse
    brute finissait stockée comme script.
    """
    import asyncio
    import json

    from app.services.script_generation.gemini import GeminiScriptGenerator

    generator = object.__new__(GeminiScriptGenerator)

    class _Connector:
        async def async_generate_text(self, prompt: str, system_prompt: str = "") -> str:
            return json.dumps(
                {
                    "scenes": [
                        {"index": 1, "title": "Accroche", "narration": "Premier texte. #Megasoft"},
                        {"index": 2, "title": "Solution", "narration": "Deuxième texte."},
                    ],
                    "legende": "Découvrez la formation [nouveau] dès maintenant",
                },
                ensure_ascii=False,
            )

    generator.connector = _Connector()

    result = asyncio.run(
        generator.generate_script("Texte source.", {"duration_target_sec": 15})
    )

    scenes = json.loads(result)
    assert [scene["title"] for scene in scenes] == ["Accroche", "Solution"]
    # Les hashtags restent réservés à la légende de publication.
    assert scenes[0]["narration"] == "Premier texte."


def test_missing_variables_are_logged(db, caplog):
    """Un prompt appauvri doit être visible dans les journaux."""
    with caplog.at_level("WARNING"):
        build_manual_script_prompt(
            db,
            {
                "category": "LOGICIEL",
                "platforms": ["TIKTOK"],
                "publication_type": "video",
                "duration_target_sec": 15,
                "extracted_terms": {"nom_produit": "CamerFlow"},
            },
            "Texte source.",
        )

    messages = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert any("variables sans valeur" in message for message in messages)
    assert any("probleme" in message for message in messages)
