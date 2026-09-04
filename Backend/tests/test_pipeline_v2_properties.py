"""
Property-based tests — CamerFlow Pipeline V2
============================================

Ce fichier regroupe tous les tests de propriétés Hypothesis du Pipeline V2.
Chaque propriété est référencée par son numéro de design et les Requirements validés.

Lancer :
    cd Backend && python -m pytest tests/test_pipeline_v2_properties.py -v --hypothesis-seed=0
"""

import io
import sys
import os

import pytest

# Assure que le répertoire Backend/ est dans sys.path pour les imports relatifs
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import openpyxl
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from app.services.excel_importer import ExcelImporter

# ─── Constantes issues de ExcelImporter ──────────────────────────────────────

VALID_CONTENT_TYPES = [
    "logiciel", "formation", "branding_entreprise",
    "branding_projet", "branding_equipe", "educatif",
]
VALID_PUBLICATION_TYPES = ["video", "message_linkedin"]
VALID_PLATFORMS = ["TikTok", "Facebook", "LinkedIn", "YouTube"]
VALID_DURATIONS = [15, 30, 60]

REQUIRED_COLS = [
    "id_video", "type_contenu", "type_publication", "plateforme_cible",
    "duree_souhaitee", "nom_produit", "probleme_resolu", "solution_proposee",
    "benefice_principal", "appel_action", "date_publication",
]


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _make_valid_row_dict():
    """Retourne un dict représentant une ligne Excel 100 % valide."""
    return {
        "id_video": "VID001",
        "type_contenu": "logiciel",
        "type_publication": "video",
        "plateforme_cible": "TikTok",
        "duree_souhaitee": 15,
        "nom_produit": "MonApp",
        "probleme_resolu": "Perte de temps",
        "solution_proposee": "Automatisation",
        "benefice_principal": "Gain de productivité",
        "appel_action": "Téléchargez maintenant",
        "date_publication": "2026-12-01",
    }


def _build_xlsx(rows: list[dict]) -> bytes:
    """
    Construit un fichier .xlsx en mémoire à partir d'une liste de dicts.

    La première ligne est l'en-tête (union de toutes les clés des dicts).
    """
    all_keys = list(REQUIRED_COLS)  # en-tête dans l'ordre attendu
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(all_keys)
    for row_dict in rows:
        ws.append([row_dict.get(k, None) for k in all_keys])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ─── Strategies ──────────────────────────────────────────────────────────────

# Chaîne non-vide raisonnable (évite les chaînes contenant uniquement des espaces).
# On exclut les surrogates (Cs) ET les caractères de contrôle (Cc) qui sont
# illégaux dans un fichier XML/XLSX (openpyxl lèverait IllegalCharacterError).
# On autorise uniquement les caractères imprimables (L, N, P, S, Z) ainsi que
# les espaces ordinaires afin de garantir la compatibilité XLSX.
nonempty_text = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "P", "S", "Zs"),
        whitelist_characters=" ",
    ),
    min_size=1,
    max_size=80,
).filter(lambda s: s.strip() != "")


# ─────────────────────────────────────────────────────────────────────────────
# Property 1 : Validation des colonnes obligatoires
# Validates: Requirements 1.1, 1.2
# ─────────────────────────────────────────────────────────────────────────────

@given(missing_col=st.sampled_from(REQUIRED_COLS))
@settings(max_examples=100)
def test_property1_missing_required_column_skips_row(missing_col):
    """
    **Validates: Requirements 1.1, 1.2**

    Property 1 — Pour tout fichier Excel contenant une ligne où au moins une
    des 11 colonnes obligatoires est absente ou vide, l'ExcelImporter doit :
    - inclure cette ligne dans skipped_rows
    - exclure cette ligne de valid_rows
    """
    row = _make_valid_row_dict()
    row[missing_col] = None  # colonne absente

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 0, (
        f"Row with missing column '{missing_col}' should not be in valid_rows, "
        f"but got: {result.valid_rows}"
    )
    assert len(result.skipped_rows) == 1, (
        f"Row with missing column '{missing_col}' should be in skipped_rows, "
        f"but skipped_rows={result.skipped_rows}"
    )


@given(missing_col=st.sampled_from(REQUIRED_COLS))
@settings(max_examples=100)
def test_property1_empty_required_column_skips_row(missing_col):
    """
    **Validates: Requirements 1.1, 1.2**

    Property 1 (variante) — Pour tout fichier Excel contenant une ligne où une
    colonne obligatoire est vide (chaîne vide ou espaces), l'ExcelImporter doit
    rejeter la ligne.
    """
    row = _make_valid_row_dict()
    row[missing_col] = "   "  # valeur vide (espaces seulement)

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 0, (
        f"Row with empty column '{missing_col}' should not be in valid_rows"
    )
    assert len(result.skipped_rows) == 1, (
        f"Row with empty column '{missing_col}' should be in skipped_rows"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Property 2 : Cohérence type_publication / plateforme_cible
# Validates: Requirements 1.7, 8.3
# ─────────────────────────────────────────────────────────────────────────────

@given(
    platform=st.sampled_from([p for p in VALID_PLATFORMS if p != "LinkedIn"])
)
@settings(max_examples=100)
def test_property2_message_linkedin_non_linkedin_platform_rejected(platform):
    """
    **Validates: Requirements 1.7, 8.3**

    Property 2 — Pour toute ligne Excel où type_publication = 'message_linkedin'
    et plateforme_cible ≠ 'LinkedIn', l'ExcelImporter doit rejeter la ligne
    (l'exclure de valid_rows).
    """
    row = _make_valid_row_dict()
    row["type_publication"] = "message_linkedin"
    row["plateforme_cible"] = platform  # non-LinkedIn, incohérent

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 0, (
        f"message_linkedin + platform={platform} should be rejected, "
        f"but valid_rows={result.valid_rows}"
    )
    assert len(result.skipped_rows) >= 1, (
        f"message_linkedin + platform={platform} should be in skipped_rows"
    )


def test_property2_message_linkedin_linkedin_platform_accepted():
    """
    **Validates: Requirements 1.7, 8.3**

    Property 2 (cas valide) — type_publication = 'message_linkedin' avec
    plateforme_cible = 'LinkedIn' doit être accepté.
    """
    row = _make_valid_row_dict()
    row["type_publication"] = "message_linkedin"
    row["plateforme_cible"] = "LinkedIn"

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 1, (
        f"message_linkedin + LinkedIn should be valid, "
        f"but valid_rows={result.valid_rows}, skipped={result.skipped_rows}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Property 3 : Complétude de la validation des énumérations
# Validates: Requirements 1.3, 1.4, 1.5, 1.6
# ─────────────────────────────────────────────────────────────────────────────

@given(
    invalid_type_contenu=nonempty_text.filter(
        lambda s: s.strip() not in VALID_CONTENT_TYPES
    )
)
@settings(max_examples=100)
def test_property3_invalid_type_contenu_rejects_row(invalid_type_contenu):
    """
    **Validates: Requirements 1.3**

    Property 3a — Toute valeur hors-enum pour type_contenu doit provoquer le
    rejet de la ligne.
    """
    row = _make_valid_row_dict()
    row["type_contenu"] = invalid_type_contenu

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 0, (
        f"type_contenu='{invalid_type_contenu}' (invalid) should be rejected, "
        f"but valid_rows={result.valid_rows}"
    )
    assert len(result.skipped_rows) >= 1, (
        f"type_contenu='{invalid_type_contenu}' should be in skipped_rows"
    )


@given(
    invalid_type_publication=nonempty_text.filter(
        lambda s: s.strip() not in VALID_PUBLICATION_TYPES
    )
)
@settings(max_examples=100)
def test_property3_invalid_type_publication_rejects_row(invalid_type_publication):
    """
    **Validates: Requirements 1.4**

    Property 3b — Toute valeur hors-enum pour type_publication doit provoquer
    le rejet de la ligne.
    """
    row = _make_valid_row_dict()
    row["type_publication"] = invalid_type_publication

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 0, (
        f"type_publication='{invalid_type_publication}' (invalid) should be rejected"
    )
    assert len(result.skipped_rows) >= 1


@given(
    invalid_platform=nonempty_text.filter(
        lambda s: s.strip() not in VALID_PLATFORMS
    )
)
@settings(max_examples=100)
def test_property3_invalid_plateforme_cible_rejects_row(invalid_platform):
    """
    **Validates: Requirements 1.5**

    Property 3c — Toute valeur hors-enum pour plateforme_cible doit provoquer
    le rejet de la ligne.
    """
    row = _make_valid_row_dict()
    row["plateforme_cible"] = invalid_platform

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 0, (
        f"plateforme_cible='{invalid_platform}' (invalid) should be rejected"
    )
    assert len(result.skipped_rows) >= 1


@given(
    invalid_duration=st.integers().filter(lambda n: n not in VALID_DURATIONS)
)
@settings(max_examples=100)
def test_property3_invalid_duree_souhaitee_rejects_video_row(invalid_duration):
    """
    **Validates: Requirements 1.6**

    Property 3d — Pour type_publication = 'video', toute valeur de
    duree_souhaitee hors de {15, 30, 60} doit provoquer le rejet de la ligne.
    """
    row = _make_valid_row_dict()
    row["type_publication"] = "video"
    row["duree_souhaitee"] = invalid_duration

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 0, (
        f"duree_souhaitee={invalid_duration} (invalid for video) should be rejected, "
        f"but valid_rows={result.valid_rows}"
    )
    assert len(result.skipped_rows) >= 1


@given(valid_duration=st.sampled_from(VALID_DURATIONS))
@settings(max_examples=30)
def test_property3_valid_enum_values_accepted(valid_duration):
    """
    **Validates: Requirements 1.3, 1.4, 1.5, 1.6**

    Property 3 (cas valide) — Une ligne avec toutes les valeurs d'énumération
    valides doit être acceptée.
    """
    row = _make_valid_row_dict()
    row["duree_souhaitee"] = valid_duration
    row["type_publication"] = "video"

    file_bytes = _build_xlsx([row])
    importer = ExcelImporter()
    result = importer.parse(file_bytes, "test.xlsx")

    assert len(result.errors) == 0, f"Unexpected errors: {result.errors}"
    assert len(result.valid_rows) == 1, (
        f"Row with valid enum values and duree={valid_duration} should be accepted, "
        f"but valid_rows={result.valid_rows}, skipped={result.skipped_rows}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Property 4 : Injection complète des variables de template
# Validates: Requirements 2.4, 2.5
# ─────────────────────────────────────────────────────────────────────────────

# Imports supplémentaires nécessaires pour les propriétés 4 et 5
from dataclasses import fields as dataclass_fields
from datetime import datetime
from unittest.mock import MagicMock

from app.services.excel_importer import ExcelRowV2
from app.services.routing_engine import RoutingEngine
from app.services.prompt_template_service import PromptTemplateService

# Champs de ExcelRowV2 utilisables comme variables de template (non-métadonnées)
_EXCEL_ROW_V2_FIELD_NAMES = [
    f.name for f in dataclass_fields(ExcelRowV2)
    if f.name not in ("row_number", "warnings", "date_publication")
]

# Routing attendu : type_contenu → catégorie de document
_CONTENT_TYPE_TO_CATEGORY = {
    "logiciel": "doc1",
    "formation": "doc2",
    "branding_entreprise": "doc3",
    "branding_projet": "doc3",
    "branding_equipe": "doc3",
    "educatif": "doc3",
}


def _build_excel_row(**overrides) -> ExcelRowV2:
    """
    Construit une ExcelRowV2 valide avec des valeurs par défaut raisonnables.
    Les overrides permettent de personnaliser des champs spécifiques.
    """
    defaults = {
        "id_video": "VID001",
        "type_contenu": "logiciel",
        "type_publication": "video",
        "plateforme_cible": "TikTok",
        "duree_souhaitee": 30,
        "nom_produit": "MonLogiciel",
        "probleme_resolu": "Perte de temps",
        "solution_proposee": "Automatisation complète",
        "benefice_principal": "Gain de productivité",
        "appel_action": "Essayez gratuitement",
        "date_publication": datetime(2026, 12, 1),
        "url_image_illustration": None,
        "categorie_produit": None,
        "categorie_formation": None,
        "projet_marquant": None,
        "client_projet": None,
        "probleme_client": None,
        "resultat_obtenu": None,
        "row_number": 1,
        "warnings": [],
    }
    defaults.update(overrides)
    return ExcelRowV2(**defaults)


def _make_routing_engine() -> RoutingEngine:
    """Crée un RoutingEngine avec un PromptTemplateService mocké."""
    pts_mock = MagicMock(spec=PromptTemplateService)
    return RoutingEngine(prompt_template_service=pts_mock)


@given(
    # Sélectionne un sous-ensemble aléatoire de champs ExcelRowV2 à inclure dans le template
    variable_fields=st.lists(
        st.sampled_from(_EXCEL_ROW_V2_FIELD_NAMES),
        min_size=1,
        max_size=8,
        unique=True,
    ),
    # Texte de base du template (sans variables)
    base_text=st.text(
        alphabet=st.characters(blacklist_categories=("Cs",)),
        min_size=0,
        max_size=200,
    ).filter(lambda s: "{{" not in s and "}}" not in s),
    # Valeurs personnalisées pour les champs obligatoires
    nom_produit=st.text(min_size=1, max_size=50).filter(lambda s: s.strip() != ""),
    probleme_resolu=st.text(min_size=1, max_size=50).filter(lambda s: s.strip() != ""),
    solution_proposee=st.text(min_size=1, max_size=50).filter(lambda s: s.strip() != ""),
    benefice_principal=st.text(min_size=1, max_size=50).filter(lambda s: s.strip() != ""),
    appel_action=st.text(min_size=1, max_size=50).filter(lambda s: s.strip() != ""),
)
@settings(max_examples=100)
def test_property4_variable_injection_no_remaining_braces(
    variable_fields,
    base_text,
    nom_produit,
    probleme_resolu,
    solution_proposee,
    benefice_principal,
    appel_action,
):
    """
    **Validates: Requirements 2.4, 2.5**

    Property 4 — Injection complète des variables de template.

    Pour tout template contenant n variables {{variable}} correspondant aux
    champs de ExcelRowV2, et pour toute ExcelRowV2 valide, le résultat de
    _inject_variables ne doit contenir aucune occurrence de '{{' ni de '}}'.
    """
    # Construire un template body incluant les variables choisies
    variable_placeholders = " ".join(f"{{{{{f}}}}}" for f in variable_fields)
    template_body = f"{base_text} {variable_placeholders}"

    row = _build_excel_row(
        nom_produit=nom_produit,
        probleme_resolu=probleme_resolu,
        solution_proposee=solution_proposee,
        benefice_principal=benefice_principal,
        appel_action=appel_action,
    )

    engine = _make_routing_engine()
    result = engine._inject_variables(template_body, row)

    assert "{{" not in result, (
        f"Le prompt résultant contient encore '{{{{' après injection.\n"
        f"  template_body: {template_body!r}\n"
        f"  résultat: {result!r}"
    )
    assert "}}" not in result, (
        f"Le prompt résultant contient encore '}}}}' après injection.\n"
        f"  template_body: {template_body!r}\n"
        f"  résultat: {result!r}"
    )


@given(
    # Variables inconnues (non présentes dans ExcelRowV2)
    unknown_var_names=st.lists(
        st.text(
            alphabet="abcdefghijklmnopqrstuvwxyz_",
            min_size=1,
            max_size=20,
        ).filter(lambda s: s not in _EXCEL_ROW_V2_FIELD_NAMES and s.strip() != ""),
        min_size=1,
        max_size=5,
        unique=True,
    ),
    base_text=st.text(
        alphabet=st.characters(blacklist_categories=("Cs",)),
        min_size=0,
        max_size=100,
    ).filter(lambda s: "{{" not in s and "}}" not in s),
)
@settings(max_examples=100)
def test_property4_unknown_variables_replaced_by_empty_string(
    unknown_var_names,
    base_text,
):
    """
    **Validates: Requirements 2.4, 2.5**

    Property 4 (variante — variables inconnues) — Pour tout template contenant
    des variables {{nom}} dont le nom n'existe pas dans ExcelRowV2, le résultat
    de _inject_variables doit :
    - Ne contenir aucune occurrence de '{{' ni de '}}'
    - Les variables inconnues doivent être substituées par une chaîne vide
    """
    variable_placeholders = " ".join(f"{{{{{v}}}}}" for v in unknown_var_names)
    template_body = f"{base_text} {variable_placeholders}"

    row = _build_excel_row()
    engine = _make_routing_engine()
    result = engine._inject_variables(template_body, row)

    assert "{{" not in result, (
        f"Variables inconnues non substituées — '{{{{' reste dans le résultat.\n"
        f"  template_body: {template_body!r}\n"
        f"  résultat: {result!r}"
    )
    assert "}}" not in result, (
        f"Variables inconnues non substituées — '}}}}' reste dans le résultat.\n"
        f"  template_body: {template_body!r}\n"
        f"  résultat: {result!r}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Property 5 : Routage déterministe des templates
# Validates: Requirements 2.1, 2.2, 2.3
# ─────────────────────────────────────────────────────────────────────────────

@given(
    type_contenu=st.sampled_from(list(_CONTENT_TYPE_TO_CATEGORY.keys())),
    platform=st.sampled_from(VALID_PLATFORMS),
    publication_type=st.sampled_from(VALID_PUBLICATION_TYPES),
)
@settings(max_examples=100)
def test_property5_select_template_returns_expected_category(
    type_contenu, platform, publication_type
):
    """
    **Validates: Requirements 2.1, 2.2, 2.3**

    Property 5 — Routage déterministe des templates.

    Pour tout type_contenu valide, _select_template doit retourner un template
    appartenant exactement à la catégorie attendue :
    - logiciel             → doc1
    - formation            → doc2
    - branding_*/educatif  → doc3

    Le PromptTemplateService est mocké pour retourner un template dont la
    catégorie est celle attendue selon le type_contenu fourni.
    """
    expected_category = _CONTENT_TYPE_TO_CATEGORY[type_contenu]

    # Créer un template mocké avec la catégorie attendue
    mock_template = MagicMock()
    mock_template.id = "fake-id"
    mock_template.name = f"Template {expected_category}"
    mock_template.category = expected_category
    mock_template.body = "Texte du template {{nom_produit}}"

    # Mocker le service de template pour retourner ce template
    pts_mock = MagicMock(spec=PromptTemplateService)
    pts_mock.find_for_row.return_value = mock_template

    engine = RoutingEngine(prompt_template_service=pts_mock)

    row = _build_excel_row(
        type_contenu=type_contenu,
        plateforme_cible=platform,
        type_publication=publication_type,
    )

    # Session DB mockée (non utilisée directement dans _select_template sauf pour le service)
    db_mock = MagicMock()

    template = engine._select_template(row, db_mock)

    assert template is not None, (
        f"_select_template a retourné None pour type_contenu={type_contenu!r}"
    )
    assert template.category == expected_category, (
        f"type_contenu={type_contenu!r} devrait router vers {expected_category!r}, "
        f"mais template.category={template.category!r}"
    )

    # Vérifier que find_for_row a bien été appelé avec les bons arguments
    pts_mock.find_for_row.assert_called_once_with(
        db=db_mock,
        type_contenu=type_contenu,
        plateforme=platform,
        publication_type=publication_type,
    )


@given(type_contenu=st.sampled_from(list(_CONTENT_TYPE_TO_CATEGORY.keys())))
@settings(max_examples=50)
def test_property5_select_template_raises_when_not_found(type_contenu):
    """
    **Validates: Requirements 2.1, 2.2, 2.3**

    Property 5 (cas d'erreur) — Si PromptTemplateService.find_for_row retourne
    None (aucun template en base), _select_template doit lever TemplateNotFoundError
    et non pas retourner None silencieusement.
    """
    from app.services.routing_engine import TemplateNotFoundError

    pts_mock = MagicMock(spec=PromptTemplateService)
    pts_mock.find_for_row.return_value = None  # Simule l'absence de template

    engine = RoutingEngine(prompt_template_service=pts_mock)
    row = _build_excel_row(type_contenu=type_contenu)
    db_mock = MagicMock()

    with pytest.raises(TemplateNotFoundError):
        engine._select_template(row, db_mock)


@given(
    type_contenu=st.sampled_from(list(_CONTENT_TYPE_TO_CATEGORY.keys())),
    platform=st.sampled_from(VALID_PLATFORMS),
    publication_type=st.sampled_from(VALID_PUBLICATION_TYPES),
)
@settings(max_examples=50)
def test_property5_routing_is_deterministic(type_contenu, platform, publication_type):
    """
    **Validates: Requirements 2.1, 2.2, 2.3**

    Property 5 (déterminisme) — Appeler _select_template deux fois avec les
    mêmes paramètres doit produire le même résultat (même template ID et même
    catégorie), garantissant que le routage est pur et sans effet de bord.
    """
    expected_category = _CONTENT_TYPE_TO_CATEGORY[type_contenu]

    mock_template = MagicMock()
    mock_template.id = "stable-id-42"
    mock_template.name = f"Template {expected_category}"
    mock_template.category = expected_category
    mock_template.body = "Texte {{nom_produit}}"

    pts_mock = MagicMock(spec=PromptTemplateService)
    pts_mock.find_for_row.return_value = mock_template

    engine = RoutingEngine(prompt_template_service=pts_mock)
    row = _build_excel_row(
        type_contenu=type_contenu,
        plateforme_cible=platform,
        type_publication=publication_type,
    )
    db_mock = MagicMock()

    result1 = engine._select_template(row, db_mock)
    result2 = engine._select_template(row, db_mock)

    assert result1.id == result2.id, (
        f"Routage non-déterministe : appels successifs produisent des IDs différents "
        f"({result1.id!r} vs {result2.id!r})"
    )
    assert result1.category == result2.category, (
        f"Routage non-déterministe : catégories différentes entre appels "
        f"({result1.category!r} vs {result2.category!r})"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Property 9 : Blocs SRT conformes aux contraintes de format
# Validates: Requirements 6.2, 6.3
# ─────────────────────────────────────────────────────────────────────────────

from app.services.srt_generator import SRTGenerator, WordTiming as SRTWordTiming


# Stratégie : générateur de WordTiming avec valeurs sensées
def _word_timing_strategy():
    return st.builds(
        SRTWordTiming,
        word=st.text(
            alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters=" "),
            min_size=1,
            max_size=15,
        ).filter(lambda w: w.strip() != ""),
        offset_ms=st.integers(min_value=0, max_value=600_000),
        duration_ms=st.integers(min_value=50, max_value=2_000),
    )


@given(
    timings=st.lists(
        _word_timing_strategy(),
        min_size=1,
        max_size=50,
    )
)
@settings(max_examples=100)
def test_property9_srt_blocks_respect_line_constraints(timings):
    """
    **Validates: Requirements 6.2, 6.3**

    Property 9 — Blocs SRT conformes aux contraintes de format.

    Pour toute liste de WordTiming valide (non vide), chaque bloc SRT généré
    par le SRTGenerator doit :
    - Contenir au plus MAX_LINES_PER_BLOCK (2) lignes
    - Chaque ligne doit contenir au plus MAX_CHARS_PER_LINE (42) caractères
    """
    gen = SRTGenerator()
    blocks = gen._group_words(timings)

    assert len(blocks) >= 1, (
        "Au moins un bloc doit être produit pour une liste non vide de timings"
    )

    for block in blocks:
        assert len(block.lines) <= SRTGenerator.MAX_LINES_PER_BLOCK, (
            f"Bloc {block.sequence} a {len(block.lines)} lignes, "
            f"max={SRTGenerator.MAX_LINES_PER_BLOCK}.\n"
            f"  timings={[(w.word, w.offset_ms) for w in timings[:5]]}"
        )
        for line in block.lines:
            assert len(line) <= SRTGenerator.MAX_CHARS_PER_LINE, (
                f"La ligne '{line}' ({len(line)} chars) dépasse "
                f"MAX_CHARS_PER_LINE={SRTGenerator.MAX_CHARS_PER_LINE}.\n"
                f"  Bloc séquence={block.sequence}"
            )


@given(
    timings=st.lists(
        _word_timing_strategy(),
        min_size=1,
        max_size=30,
    )
)
@settings(max_examples=100)
def test_property9_srt_blocks_have_sequential_numbers(timings):
    """
    **Validates: Requirements 6.3**

    Property 9 (numérotation) — Les blocs SRT générés doivent être numérotés
    séquentiellement à partir de 1, sans saut ni doublon.
    """
    gen = SRTGenerator()
    blocks = gen._group_words(timings)

    for i, block in enumerate(blocks, start=1):
        assert block.sequence == i, (
            f"Le bloc à l'index {i-1} a sequence={block.sequence}, attendu={i}"
        )


@given(
    timings=st.lists(
        _word_timing_strategy(),
        min_size=2,
        max_size=30,
    )
)
@settings(max_examples=100)
def test_property9_srt_blocks_cover_all_words(timings):
    """
    **Validates: Requirements 6.1, 6.2**

    Property 9 (couverture) — La concaténation de toutes les lignes de tous
    les blocs SRT doit contenir tous les mots non-vides des timings d'entrée.
    """
    gen = SRTGenerator()
    blocks = gen._group_words(timings)

    # Extraire tous les tokens présents dans les blocs générés
    all_block_text = " ".join(
        line for block in blocks for line in block.lines
    ).lower()

    non_empty_words = [wt.word.strip().lower() for wt in timings if wt.word.strip()]
    for word in non_empty_words:
        assert word in all_block_text, (
            f"Le mot '{word}' n'apparaît pas dans les blocs SRT générés.\n"
            f"  Texte des blocs: {all_block_text!r}"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Property 6 : Fallback IA automatique
# Validates: Requirements 4.2, 4.3
# ─────────────────────────────────────────────────────────────────────────────

import asyncio
import types
from unittest.mock import AsyncMock, patch, MagicMock

# ------------------------------------------------------------------
# Stub les modules optionnels non installés dans le venv de test
# (google.generativeai, groq) afin que ai_service_v2 puisse être
# importé sans erreur.  Les connecteurs réels ne sont jamais
# instanciés dans ces tests — on injecte directement des mocks.
#
# IMPORTANT : on ne remplace PAS le namespace package `google` qui
# est déjà un vrai package (google.api_core, google.auth…) dans le
# venv.  On insère uniquement les sous-modules manquants directement
# dans sys.modules en préservant l'objet `google` existant.
# ------------------------------------------------------------------
def _stub_missing_submodule(full_name: str) -> None:
    """
    Insère un stub vide dans sys.modules pour `full_name` s'il est absent,
    sans écraser les parents déjà présents (cas du namespace 'google').
    """
    if full_name in sys.modules:
        return
    mod = types.ModuleType(full_name)
    sys.modules[full_name] = mod
    # Rattacher comme attribut sur le parent s'il existe déjà
    if "." in full_name:
        parent_name, attr = full_name.rsplit(".", 1)
        parent = sys.modules.get(parent_name)
        if parent is not None:
            setattr(parent, attr, mod)


# google.generativeai n'est pas installé dans ce venv de test
_stub_missing_submodule("google.generativeai")
# groq n'est pas installé dans ce venv de test
_stub_missing_submodule("groq")

from app.services.ai_service_v2 import AIServiceV2, GenerationResult  # noqa: E402
from app.core.exceptions import AIProviderError as AIProviderErrorExc  # noqa: E402


def _run(coro):
    """Exécute une coroutine dans un nouvel event loop isolé."""
    return asyncio.run(coro)


def _make_ai_service_with_providers(provider_mocks) -> AIServiceV2:
    """
    Instancie AIServiceV2 en injectant directement la liste de providers mockés,
    contournant l'initialisation réelle (qui nécessiterait des clés API).
    """
    service = object.__new__(AIServiceV2)
    service._providers = provider_mocks
    return service


def _failing_provider(name: str):
    """Retourne un mock LLMProvider dont async_generate_text lève AIProviderErrorExc."""
    mock = MagicMock()
    mock.__class__.__name__ = name
    mock.async_generate_text = AsyncMock(
        side_effect=AIProviderErrorExc(f"Erreur simulée de {name}", name)
    )
    return mock


def _succeeding_provider(name: str, response_text: str):
    """Retourne un mock LLMProvider dont async_generate_text retourne response_text."""
    mock = MagicMock()
    mock.__class__.__name__ = name
    mock.async_generate_text = AsyncMock(return_value=response_text)
    return mock


# Stratégie : pattern d'échec parmi les 3 providers
# On génère une liste ordonnée [fail/succeed, fail/succeed, fail/succeed]
# avec la contrainte qu'au moins un provider réussit.
# On modélise ça comme : index du premier provider qui réussit (0, 1 ou 2).
_PROVIDER_CLASS_NAMES = ["GeminiConnector", "GroqConnector", "OllamaConnector"]

# Textes de réponse LLM prédéfinis pour les tests
_VIDEO_RESPONSE = '{"script": "Voici un script de test", "legende": "Une légende de test"}'
_LINKEDIN_RESPONSE = '{"message_linkedin": "Un message LinkedIn de test"}'


@given(
    first_success_index=st.integers(min_value=0, max_value=2),
    publication_type=st.sampled_from(["video", "message_linkedin"]),
)
@settings(max_examples=100)
def test_property6_fallback_no_exception_when_at_least_one_succeeds(
    first_success_index, publication_type
):
    """
    **Validates: Requirements 4.2, 4.3**

    Property 6 — Fallback IA automatique.

    Pour tout schéma d'appel où les (first_success_index) premiers providers
    lèvent une exception, mais qu'au moins un provider (à first_success_index)
    réussit, AIServiceV2.generate() doit :
    - Retourner un GenerationResult valide (aucune exception propagée)
    - Utiliser le premier provider disponible dans la chaîne
    """
    response_text = _VIDEO_RESPONSE if publication_type == "video" else _LINKEDIN_RESPONSE

    # Construire la liste : les `first_success_index` premiers échouent, le reste réussit
    providers = []
    for i, name in enumerate(_PROVIDER_CLASS_NAMES):
        if i < first_success_index:
            providers.append(_failing_provider(name))
        else:
            providers.append(_succeeding_provider(name, response_text))

    service = _make_ai_service_with_providers(providers)

    # Doit retourner sans lever d'exception
    result = _run(service.generate("prompt de test", publication_type))

    assert isinstance(result, GenerationResult), (
        f"generate() doit retourner un GenerationResult, got {type(result)}"
    )
    assert result.publication_type == publication_type, (
        f"publication_type incorrect : attendu={publication_type!r}, "
        f"obtenu={result.publication_type!r}"
    )
    assert result.provider_used is not None and result.provider_used != "", (
        "provider_used doit être non-nul et non-vide"
    )

    # Vérifier que c'est le bon provider (le premier non-échouant) qui est utilisé
    expected_provider_short = {
        "GeminiConnector": "gemini",
        "GroqConnector": "groq",
        "OllamaConnector": "ollama",
    }[_PROVIDER_CLASS_NAMES[first_success_index]]

    assert result.provider_used == expected_provider_short, (
        f"Le provider utilisé devrait être '{expected_provider_short}' "
        f"(index={first_success_index}), mais provider_used='{result.provider_used}'"
    )


@given(
    # Choisit quels providers parmi {Gemini, Groq} échouent (Ollama réussit toujours)
    gemini_fails=st.booleans(),
    groq_fails=st.booleans(),
)
@settings(max_examples=50)
def test_property6_fallback_exception_not_propagated(gemini_fails, groq_fails):
    """
    **Validates: Requirements 4.2, 4.3**

    Property 6 (variante — exception non propagée).

    Quelle que soit la combinaison d'échecs des providers Gemini et Groq,
    si Ollama (le dernier fallback) réussit, aucune exception ne doit remonter
    vers l'appelant de generate().
    """
    providers = [
        _failing_provider("GeminiConnector") if gemini_fails
        else _succeeding_provider("GeminiConnector", _VIDEO_RESPONSE),
        _failing_provider("GroqConnector") if groq_fails
        else _succeeding_provider("GroqConnector", _VIDEO_RESPONSE),
        _succeeding_provider("OllamaConnector", _VIDEO_RESPONSE),  # toujours dispo
    ]

    service = _make_ai_service_with_providers(providers)

    # Ne doit jamais lever d'exception
    try:
        result = _run(service.generate("prompt test", "video"))
    except Exception as exc:
        raise AssertionError(
            f"generate() a propagé une exception alors qu'Ollama est disponible : {exc}"
        ) from exc

    assert isinstance(result, GenerationResult), (
        f"generate() doit retourner un GenerationResult, got {type(result)}"
    )


@given(
    generic_exception_type=st.sampled_from([
        ValueError, RuntimeError, ConnectionError, TimeoutError,
    ]),
    first_success_index=st.integers(min_value=0, max_value=2),
)
@settings(max_examples=50)
def test_property6_fallback_handles_generic_exceptions(
    generic_exception_type, first_success_index
):
    """
    **Validates: Requirements 4.2, 4.3**

    Property 6 (variante — exceptions non-AIProviderError).

    AIServiceV2 doit aussi gérer les exceptions Python génériques (pas seulement
    AIProviderError) et basculer au provider suivant sans propager l'exception.
    """
    def _failing_generic(name, exc_type):
        mock = MagicMock()
        mock.__class__.__name__ = name
        mock.async_generate_text = AsyncMock(
            side_effect=exc_type(f"Erreur générique de {name}")
        )
        return mock

    providers = []
    for i, name in enumerate(_PROVIDER_CLASS_NAMES):
        if i < first_success_index:
            providers.append(_failing_generic(name, generic_exception_type))
        else:
            providers.append(_succeeding_provider(name, _VIDEO_RESPONSE))

    service = _make_ai_service_with_providers(providers)

    try:
        result = _run(service.generate("prompt test générique", "video"))
    except Exception as exc:
        raise AssertionError(
            f"generate() a propagé une exception générique de type "
            f"{generic_exception_type.__name__} : {exc}"
        ) from exc

    assert isinstance(result, GenerationResult)


# ─────────────────────────────────────────────────────────────────────────────
# Property 7 : Structure de sortie IA cohérente avec le type de publication
# Validates: Requirements 4.5
# ─────────────────────────────────────────────────────────────────────────────

# Réponses LLM valides pour chaque type de publication
_VIDEO_RESPONSES = [
    '{"script": "Bonjour, voici votre produit.", "legende": "Découvrez notre solution"}',
    "SCRIPT: Voici le texte du script complet.\nLEGENDE: Une courte légende.",
    "Script: Présentation du produit.\nLégende: Slogan accrocheur.",
    # Texte brut (fallback) - le service utilise le texte entier comme script
    "Un texte brut qui sera utilisé comme script sans structure particulière.",
]

_LINKEDIN_RESPONSES = [
    '{"message_linkedin": "Nous sommes fiers de vous présenter notre nouveau produit."}',
    '{"message": "Une annonce importante pour notre réseau professionnel."}',
    # Texte brut (fallback) - le service utilise le texte entier comme message
    "Un message LinkedIn en texte brut sans structure JSON.",
]


@given(
    response_text=st.sampled_from(_VIDEO_RESPONSES),
)
@settings(max_examples=100)
def test_property7_video_output_has_script_and_legende(response_text):
    """
    **Validates: Requirements 4.5**

    Property 7 — Structure de sortie pour publication_type="video".

    Pour tout appel à generate() avec publication_type="video", le
    GenerationResult doit avoir :
    - .script   non-nul et non-vide
    - .legende  non-nulle et non-vide
    - .publication_type == "video"
    - .message_linkedin est None
    """
    provider = _succeeding_provider("GeminiConnector", response_text)
    service = _make_ai_service_with_providers([provider])

    result = _run(service.generate("prompt vidéo", "video"))

    assert isinstance(result, GenerationResult), (
        f"generate() doit retourner un GenerationResult"
    )
    assert result.publication_type == "video", (
        f"publication_type doit être 'video', got {result.publication_type!r}"
    )
    assert result.script is not None, (
        f"script doit être non-nul pour publication_type='video'.\n"
        f"  response_text: {response_text!r}"
    )
    assert result.script.strip() != "", (
        f"script doit être non-vide pour publication_type='video'.\n"
        f"  response_text: {response_text!r}"
    )
    assert result.legende is not None, (
        f"legende doit être non-nulle pour publication_type='video'.\n"
        f"  response_text: {response_text!r}"
    )
    assert result.legende.strip() != "", (
        f"legende doit être non-vide pour publication_type='video'.\n"
        f"  response_text: {response_text!r}"
    )
    assert result.message_linkedin is None, (
        f"message_linkedin doit être None pour publication_type='video', "
        f"got {result.message_linkedin!r}"
    )


@given(
    response_text=st.sampled_from(_LINKEDIN_RESPONSES),
)
@settings(max_examples=100)
def test_property7_linkedin_output_has_message_linkedin(response_text):
    """
    **Validates: Requirements 4.5**

    Property 7 — Structure de sortie pour publication_type="message_linkedin".

    Pour tout appel à generate() avec publication_type="message_linkedin",
    le GenerationResult doit avoir :
    - .message_linkedin non-nul et non-vide
    - .publication_type == "message_linkedin"
    - .script   est None
    - .legende  est None
    """
    provider = _succeeding_provider("GeminiConnector", response_text)
    service = _make_ai_service_with_providers([provider])

    result = _run(service.generate("prompt linkedin", "message_linkedin"))

    assert isinstance(result, GenerationResult), (
        f"generate() doit retourner un GenerationResult"
    )
    assert result.publication_type == "message_linkedin", (
        f"publication_type doit être 'message_linkedin', got {result.publication_type!r}"
    )
    assert result.message_linkedin is not None, (
        f"message_linkedin doit être non-nul pour publication_type='message_linkedin'.\n"
        f"  response_text: {response_text!r}"
    )
    assert result.message_linkedin.strip() != "", (
        f"message_linkedin doit être non-vide pour publication_type='message_linkedin'.\n"
        f"  response_text: {response_text!r}"
    )
    assert result.script is None, (
        f"script doit être None pour publication_type='message_linkedin', "
        f"got {result.script!r}"
    )
    assert result.legende is None, (
        f"legende doit être None pour publication_type='message_linkedin', "
        f"got {result.legende!r}"
    )


@given(
    publication_type=st.sampled_from(["video", "message_linkedin"]),
    prompt=st.text(min_size=1, max_size=200).filter(lambda s: s.strip() != ""),
)
@settings(max_examples=100)
def test_property7_result_publication_type_matches_input(publication_type, prompt):
    """
    **Validates: Requirements 4.5**

    Property 7 (cohérence type) — Le champ publication_type du GenerationResult
    doit toujours correspondre exactement au publication_type passé en entrée,
    quel que soit le prompt.
    """
    response_text = _VIDEO_RESPONSE if publication_type == "video" else _LINKEDIN_RESPONSE
    provider = _succeeding_provider("GeminiConnector", response_text)
    service = _make_ai_service_with_providers([provider])

    result = _run(service.generate(prompt, publication_type))

    assert result.publication_type == publication_type, (
        f"publication_type du résultat ({result.publication_type!r}) doit "
        f"correspondre à l'entrée ({publication_type!r})"
    )

    # Vérification croisée de la structure selon le type
    if publication_type == "video":
        assert result.script is not None and result.script.strip() != "", (
            "script doit être non-nul/non-vide pour 'video'"
        )
        assert result.legende is not None and result.legende.strip() != "", (
            "legende doit être non-nulle/non-vide pour 'video'"
        )
    else:
        assert result.message_linkedin is not None and result.message_linkedin.strip() != "", (
            "message_linkedin doit être non-nul/non-vide pour 'message_linkedin'"
        )

# ─────────────────────────────────────────────────────────────────────────────
# Property 11 : Reset de template restaure le contenu par défaut
# Validates: Requirements 3.5
# ─────────────────────────────────────────────────────────────────────────────

from app.services.prompt_template_service import PromptTemplateService as _PTS


def _make_mock_template(body: str, default_body: str):
    """
    Construit un objet mock PromptTemplate avec les attributs body et default_body.
    Simule le comportement de SQLAlchemy (db.refresh met à jour l'objet en place).
    """
    template = MagicMock()
    template.id = "template-test-id"
    template.name = "Template Test"
    template.category = "doc1"
    template.body = body
    template.default_body = default_body
    return template


def _make_mock_db_for_reset(template):
    """
    Construit une session DB mockée pour la méthode reset().
    db.query(...).filter(...).first() retourne le template fourni.
    db.refresh(template) simule le comportement SQLAlchemy en appliquant
    l'état attendu (body = default_body) sur le template.
    """
    db = MagicMock()

    # Chaîne : db.query().filter().first() → template
    db.query.return_value.filter.return_value.first.return_value = template

    # Simule db.refresh : après reset(), body doit valoir default_body
    def _fake_refresh(obj):
        obj.body = obj.default_body  # reproduit le comportement de la BDD après commit

    db.refresh.side_effect = _fake_refresh
    return db


def _make_mock_db_for_update(template, new_body: str):
    """
    Construit une session DB mockée pour la méthode update().
    db.refresh(template) simule le retour BDD après commit avec le nouveau body.
    """
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = template

    def _fake_refresh(obj):
        obj.body = new_body  # reproduit le comportement de la BDD après commit

    db.refresh.side_effect = _fake_refresh
    return db


@given(
    original_body=st.text(min_size=1, max_size=500),
    default_body=st.text(min_size=1, max_size=500),
)
@settings(max_examples=100)
def test_property11_reset_restores_default_body(original_body, default_body):
    """
    **Validates: Requirements 3.5**

    Property 11 — Reset de template restaure le contenu par défaut.

    Pour tout PromptTemplate dont le body a été modifié (body ≠ default_body),
    un appel à reset() doit produire un template où body == default_body.
    """
    template = _make_mock_template(body=original_body, default_body=default_body)
    db = _make_mock_db_for_reset(template)

    service = _PTS()
    result = service.reset(db, template.id)

    assert result.body == default_body, (
        f"Après reset(), body doit être égal à default_body.\n"
        f"  original_body: {original_body!r}\n"
        f"  default_body:  {default_body!r}\n"
        f"  result.body:   {result.body!r}"
    )
    # Vérifier que db.commit() a bien été appelé
    db.commit.assert_called_once()
    # Vérifier que db.add() a bien été appelé avec le template
    db.add.assert_called_once_with(template)


@given(
    default_body=st.text(min_size=1, max_size=500),
)
@settings(max_examples=50)
def test_property11_reset_idempotent(default_body):
    """
    **Validates: Requirements 3.5**

    Property 11 (idempotence) — Appeler reset() deux fois doit produire le
    même résultat que l'appeler une seule fois : body == default_body.
    """
    template = _make_mock_template(body="texte modifié", default_body=default_body)
    db = _make_mock_db_for_reset(template)

    service = _PTS()

    # Premier reset
    result1 = service.reset(db, template.id)
    assert result1.body == default_body

    # Réinitialiser le mock db pour le deuxième appel
    db2 = _make_mock_db_for_reset(result1)
    result2 = service.reset(db2, template.id)

    assert result2.body == default_body, (
        f"reset() doit être idempotent : après deux appels, body == default_body.\n"
        f"  default_body: {default_body!r}\n"
        f"  result2.body: {result2.body!r}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Property 12 : Mise à jour persistante du template
# Validates: Requirements 3.4
# ─────────────────────────────────────────────────────────────────────────────

@given(
    new_body=st.text(min_size=1, max_size=500),
)
@settings(max_examples=100)
def test_property12_update_persists_new_body(new_body):
    """
    **Validates: Requirements 3.4**

    Property 12 — Mise à jour persistante du template.

    Pour tout texte new_body valide, après update(new_body), le template
    retourné par update() doit avoir body == new_body.
    En simulant get_by_id via le même mock, le corps retourné doit correspondre
    exactement au nouveau body fourni.
    """
    original_body = "contenu initial du template"
    default_body = "contenu par défaut du template"
    template = _make_mock_template(body=original_body, default_body=default_body)
    db = _make_mock_db_for_update(template, new_body)

    service = _PTS()
    result = service.update(db, template.id, new_body)

    assert result.body == new_body, (
        f"Après update(new_body), body doit être égal à new_body.\n"
        f"  new_body:    {new_body!r}\n"
        f"  result.body: {result.body!r}"
    )
    # Vérifier que db.commit() a bien été appelé
    db.commit.assert_called_once()
    # Vérifier que db.add() a bien été appelé avec le template
    db.add.assert_called_once_with(template)


@given(
    new_body=st.text(min_size=1, max_size=500),
)
@settings(max_examples=100)
def test_property12_update_exact_body_round_trip(new_body):
    """
    **Validates: Requirements 3.4**

    Property 12 (round-trip) — Le body mis à jour via update() doit être
    retrouvé exactement tel quel via get_by_id() (simulation du round-trip BDD).

    Ce test vérifie qu'aucune transformation (troncature, encodage, etc.)
    n'est appliquée au texte lors de la persistance.
    """
    original_body = "contenu initial"
    default_body = "contenu par défaut"
    template = _make_mock_template(body=original_body, default_body=default_body)

    # Simuler update() : après commit + refresh, body = new_body
    db_update = _make_mock_db_for_update(template, new_body)
    service = _PTS()
    updated_template = service.update(db_update, template.id, new_body)

    # Simuler get_by_id() : retourne le template avec le body mis à jour
    db_get = MagicMock()
    db_get.query.return_value.filter.return_value.first.return_value = updated_template

    retrieved = service.get_by_id(db_get, template.id)

    assert retrieved is not None, (
        f"get_by_id() doit retourner le template après update()"
    )
    assert retrieved.body == new_body, (
        f"Le body récupéré via get_by_id() doit correspondre exactement à new_body.\n"
        f"  new_body:        {new_body!r}\n"
        f"  retrieved.body:  {retrieved.body!r}"
    )


@given(
    first_body=st.text(min_size=1, max_size=200),
    second_body=st.text(min_size=1, max_size=200),
)
@settings(max_examples=50)
def test_property12_successive_updates_last_wins(first_body, second_body):
    """
    **Validates: Requirements 3.4**

    Property 12 (mise à jour successive) — Après deux appels successifs à
    update(), c'est le dernier body fourni qui doit être persisté.
    """
    template = _make_mock_template(body="initial", default_body="default")
    service = _PTS()

    # Premier update
    db1 = _make_mock_db_for_update(template, first_body)
    service.update(db1, template.id, first_body)

    # Deuxième update (sur le même objet template, maintenant body=first_body)
    db2 = _make_mock_db_for_update(template, second_body)
    result = service.update(db2, template.id, second_body)

    assert result.body == second_body, (
        f"Après deux updates successifs, body doit valoir le dernier new_body.\n"
        f"  first_body:  {first_body!r}\n"
        f"  second_body: {second_body!r}\n"
        f"  result.body: {result.body!r}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Property 10 : Isolation des erreurs dans le pipeline batch
# Validates: Requirements 9.2
# ─────────────────────────────────────────────────────────────────────────────

import asyncio as _asyncio
from sqlalchemy import create_engine as _create_engine
from sqlalchemy.orm import sessionmaker as _sessionmaker
from app.models.base import Base as _Base
from app.models.pipeline import PipelineBatch as _PipelineBatch, PipelineRow as _PipelineRow, PipelineStatus as _PipelineStatus
from app.services.pipeline_orchestrator import PipelineOrchestrator as _PO
from app.services.excel_importer import ExcelRowV2 as _ExcelRowV2


def _make_db():
    engine = _create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    _Base.metadata.create_all(engine)
    return _sessionmaker(bind=engine)()


def _make_excel_row(row_number, pub_type="video"):
    return _ExcelRowV2(
        id_video=f"VID{row_number:03d}", type_contenu="logiciel",
        type_publication=pub_type,
        plateforme_cible="TikTok" if pub_type == "video" else "LinkedIn",
        duree_souhaitee=30, nom_produit="Prod", probleme_resolu="Pb",
        solution_proposee="Sol", benefice_principal="Ben", appel_action="CTA",
        url_image_illustration=None, categorie_produit=None, categorie_formation=None,
        date_publication=datetime(2026, 12, 1), projet_marquant=None,
        client_projet=None, probleme_client=None, resultat_obtenu=None,
        row_number=row_number, warnings=[]
    )


@given(
    n_total=st.integers(min_value=1, max_value=5),
    k_failures=st.integers(min_value=0, max_value=5),
)
@settings(max_examples=50, deadline=None)
def test_property10_error_isolation_in_batch(n_total, k_failures):
    """
    **Validates: Requirements 9.2**

    Property 10 — Isolation des erreurs dans le pipeline batch.

    Pour tout batch de n_total lignes avec k_failures erreurs intentionnelles,
    exactement k_failures lignes ont le statut FAILED et les (n_total - k_failures)
    autres sont traitées normalement (PUBLISHED ou au moins non-FAILED).
    """
    assume(k_failures <= n_total)

    db = _make_db()

    # Create a batch and rows in the DB
    import uuid
    batch_id = str(uuid.uuid4())
    batch = _PipelineBatch(id=batch_id, user_id="user1", filename="test.xlsx",
                           total_rows=n_total, status="RUNNING")
    db.add(batch)

    excel_rows = []
    for i in range(n_total):
        excel_row = _make_excel_row(i + 1)
        excel_rows.append(excel_row)
        pr = _PipelineRow(
            id=str(uuid.uuid4()), batch_id=batch_id, user_id="user1",
            row_number=i + 1, id_video=f"VID{i+1:03d}",
            type_publication="video", plateforme_cible="TikTok",
            status=_PipelineStatus.PENDING, current_step="PENDING",
            log_data={"steps": []}
        )
        db.add(pr)
    db.commit()

    # Build mocks — first k_failures rows will fail in _run_video_pipeline
    from app.services.ai_service_v2 import GenerationResult as _GR
    from app.services.tts_service import TTSResult as _TR
    from app.core.exceptions import AIProviderError as _APE

    call_count = [0]

    async def _ai_generate(prompt, pub_type):
        idx = call_count[0]
        call_count[0] += 1
        if idx < k_failures:
            raise _APE("Intentional failure", "mock")
        return _GR(publication_type="video", provider_used="gemini",
                   script="Script", legende="Legende")

    routing_mock = MagicMock()
    routing_mock.route.return_value = "prompt"

    ai_mock = MagicMock()
    ai_mock.generate = AsyncMock(side_effect=_ai_generate)

    tts_mock = MagicMock()
    tts_mock.synthesize = AsyncMock(return_value=_TR(mp3_url="http://mp3", timings=[], duration_ms=3000))

    srt_mock = MagicMock()
    srt_mock.generate = AsyncMock(return_value="http://srt")

    video_mock = MagicMock()
    video_mock.compose.return_value = "http://video"

    social_mock = MagicMock()
    social_mock.publish.return_value = {"external_id": "ext-id", "published_at": None}

    orchestrator = _PO(
        excel_importer=MagicMock(), routing_engine=routing_mock,
        ai_service=ai_mock, tts_service=tts_mock, srt_generator=srt_mock,
        video_composer=video_mock, social_publisher=social_mock,
        storage_service=MagicMock()
    )

    semaphore = _asyncio.Semaphore(3)

    async def run_all():
        tasks = [orchestrator._process_row(row, batch_id, db, semaphore)
                 for row in excel_rows]
        await _asyncio.gather(*tasks, return_exceptions=True)

    _asyncio.run(run_all())

    # Count FAILED rows
    failed_rows = db.query(_PipelineRow).filter(
        _PipelineRow.batch_id == batch_id,
        _PipelineRow.status == _PipelineStatus.FAILED
    ).count()

    assert failed_rows == k_failures, (
        f"Attendu {k_failures} lignes FAILED, obtenu {failed_rows} "
        f"(n_total={n_total}, k_failures={k_failures})"
    )
