"""
Tests unitaires pour RoutingEngine (Backend/app/services/routing_engine.py).

Couvre les 5 cas de test définis dans la tâche 4.2 :
  1. type_contenu = logiciel → template catégorie doc1
  2. type_contenu = formation → template catégorie doc2
  3. type_contenu = branding_projet → template catégorie doc3
  4. Variable manquante dans la ligne → remplacée par "" dans le prompt
  5. Plateforme TikTok → instructions accroche 1re seconde présentes dans le prompt

Requirements: 2.1, 2.2, 2.3, 2.5
"""

from datetime import datetime
import logging
from unittest.mock import MagicMock, patch

import pytest

from app.models.prompt_template import PromptTemplate
from app.services.excel_importer import ExcelRowV2
from app.services.routing_engine import RoutingEngine, TemplateNotFoundError
from app.services.prompt_template_service import PromptTemplateService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_excel_row(**overrides) -> ExcelRowV2:
    """Retourne une ExcelRowV2 valide avec des valeurs par défaut, surchargeable via kwargs."""
    defaults = dict(
        id_video="VID001",
        type_contenu="logiciel",
        type_publication="video",
        plateforme_cible="TikTok",
        duree_souhaitee=30,
        nom_produit="MonApp",
        probleme_resolu="Trop de clics",
        solution_proposee="Interface simplifiée",
        benefice_principal="Gain de temps",
        appel_action="Essayez gratuitement",
        date_publication=datetime(2026, 12, 1),
        row_number=1,
        warnings=[],
    )
    defaults.update(overrides)
    return ExcelRowV2(**defaults)


def _make_template(
    category: str = "doc1",
    body: str = "Template body: {{nom_produit}} — {{probleme_resolu}}",
    platform: str = "TikTok",
    content_type: str = "logiciel",
) -> PromptTemplate:
    """Crée un PromptTemplate minimal pour les mocks."""
    tpl = PromptTemplate()
    tpl.id = "test-template-id"
    tpl.name = f"Template {category} {platform}"
    tpl.category = category
    tpl.content_type = content_type
    tpl.platform = platform
    tpl.publication_type = "all"
    tpl.body = body
    tpl.default_body = body
    return tpl


def _make_routing_engine(find_for_row_return=None) -> tuple[RoutingEngine, MagicMock]:
    """
    Crée un RoutingEngine avec un PromptTemplateService mocké.

    Retourne (engine, mock_pts) pour que les tests puissent inspecter les appels.
    """
    mock_pts = MagicMock(spec=PromptTemplateService)
    mock_pts.find_for_row.return_value = find_for_row_return
    engine = RoutingEngine(prompt_template_service=mock_pts)
    return engine, mock_pts


def _make_db() -> MagicMock:
    """Retourne un mock de Session SQLAlchemy."""
    return MagicMock()


# ---------------------------------------------------------------------------
# Test 1 — type_contenu = logiciel → template catégorie doc1
# ---------------------------------------------------------------------------


class TestRoutingLogiciel:
    """Requirement 2.1 — logiciel est routé vers la catégorie doc1."""

    def test_logiciel_selects_doc1_template(self):
        """
        Pour type_contenu='logiciel', route() doit appeler find_for_row avec
        type_contenu='logiciel' et le template retourné doit appartenir à doc1.
        """
        template_doc1 = _make_template(category="doc1", content_type="logiciel")
        engine, mock_pts = _make_routing_engine(find_for_row_return=template_doc1)
        db = _make_db()

        row = _make_excel_row(type_contenu="logiciel", plateforme_cible="TikTok")
        prompt = engine.route(row, db)

        # Vérification que find_for_row a été appelé avec le bon type_contenu
        mock_pts.find_for_row.assert_called_once_with(
            db=db,
            type_contenu="logiciel",
            plateforme="TikTok",
            publication_type="video",
        )

        # Le template retourné est bien de catégorie doc1
        assert template_doc1.category == "doc1"

        # Le prompt est une chaîne non vide
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_logiciel_route_uses_template_body(self):
        """Le prompt assemblé doit contenir le body du template (après injection)."""
        body = "Logiciel : {{nom_produit}} résout {{probleme_resolu}}"
        template_doc1 = _make_template(category="doc1", body=body)
        engine, _ = _make_routing_engine(find_for_row_return=template_doc1)
        db = _make_db()

        row = _make_excel_row(
            type_contenu="logiciel",
            nom_produit="CamerFlow",
            probleme_resolu="Montage vidéo complexe",
        )
        prompt = engine.route(row, db)

        # Les variables ont été injectées
        assert "CamerFlow" in prompt
        assert "Montage vidéo complexe" in prompt
        # Aucune variable résiduelle
        assert "{{" not in prompt
        assert "}}" not in prompt


# ---------------------------------------------------------------------------
# Test 2 — type_contenu = formation → template catégorie doc2
# ---------------------------------------------------------------------------


class TestRoutingFormation:
    """Requirement 2.2 — formation est routé vers la catégorie doc2."""

    def test_formation_selects_doc2_template(self):
        """
        Pour type_contenu='formation', route() doit appeler find_for_row avec
        type_contenu='formation' et le template retourné doit appartenir à doc2.
        """
        template_doc2 = _make_template(
            category="doc2",
            content_type="formation",
            platform="Facebook",
            body="Formation : {{nom_produit}} pour {{benefice_principal}}",
        )
        engine, mock_pts = _make_routing_engine(find_for_row_return=template_doc2)
        db = _make_db()

        row = _make_excel_row(
            type_contenu="formation",
            plateforme_cible="Facebook",
            type_publication="video",
        )
        prompt = engine.route(row, db)

        # find_for_row appelé avec type_contenu='formation'
        mock_pts.find_for_row.assert_called_once_with(
            db=db,
            type_contenu="formation",
            plateforme="Facebook",
            publication_type="video",
        )

        # Le template est bien de catégorie doc2
        assert template_doc2.category == "doc2"

        # Prompt valide
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_formation_route_injects_variables(self):
        """Les variables du template doc2 sont correctement injectées."""
        body = "Formation '{{nom_produit}}' — Bénéfice : {{benefice_principal}}"
        template_doc2 = _make_template(category="doc2", body=body)
        engine, _ = _make_routing_engine(find_for_row_return=template_doc2)
        db = _make_db()

        row = _make_excel_row(
            type_contenu="formation",
            nom_produit="Formation Python",
            benefice_principal="Productivité doublée",
        )
        prompt = engine.route(row, db)

        assert "Formation Python" in prompt
        assert "Productivité doublée" in prompt
        assert "{{" not in prompt


# ---------------------------------------------------------------------------
# Test 3 — type_contenu = branding_projet → template catégorie doc3
# ---------------------------------------------------------------------------


class TestRoutingBrandingProjet:
    """Requirement 2.3 — branding_projet est routé vers la catégorie doc3."""

    def test_branding_projet_selects_doc3_template(self):
        """
        Pour type_contenu='branding_projet', route() doit sélectionner un template
        de catégorie doc3.
        """
        template_doc3 = _make_template(
            category="doc3",
            content_type="branding_projet",
            platform="LinkedIn",
            body="Projet {{nom_produit}} — {{solution_proposee}}",
        )
        engine, mock_pts = _make_routing_engine(find_for_row_return=template_doc3)
        db = _make_db()

        row = _make_excel_row(
            type_contenu="branding_projet",
            plateforme_cible="LinkedIn",
            type_publication="video",
        )
        prompt = engine.route(row, db)

        # find_for_row appelé avec type_contenu='branding_projet'
        mock_pts.find_for_row.assert_called_once_with(
            db=db,
            type_contenu="branding_projet",
            plateforme="LinkedIn",
            publication_type="video",
        )

        # Le template est de catégorie doc3
        assert template_doc3.category == "doc3"

        # Prompt valide
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    @pytest.mark.parametrize("type_contenu", [
        "branding_entreprise",
        "branding_equipe",
        "educatif",
    ])
    def test_other_doc3_content_types_also_route_to_doc3(self, type_contenu):
        """
        Les autres types de contenu mappés sur doc3
        (branding_entreprise, branding_equipe, educatif)
        doivent également appeler find_for_row avec leur valeur exacte.
        """
        template_doc3 = _make_template(category="doc3", content_type=type_contenu)
        engine, mock_pts = _make_routing_engine(find_for_row_return=template_doc3)
        db = _make_db()

        row = _make_excel_row(type_contenu=type_contenu)
        engine.route(row, db)

        mock_pts.find_for_row.assert_called_once()
        call_kwargs = mock_pts.find_for_row.call_args[1]
        assert call_kwargs["type_contenu"] == type_contenu


# ---------------------------------------------------------------------------
# Test 4 — Variable manquante → remplacée par "" dans le prompt
# ---------------------------------------------------------------------------


class TestVariableInjection:
    """Requirement 2.5 — variable absente de ExcelRowV2 → substituée par chaîne vide + log WARNING."""

    def test_unknown_variable_replaced_by_empty_string(self, caplog):
        """
        Une variable {{variable_inconnue}} absente de ExcelRowV2 doit être remplacée
        par une chaîne vide et un WARNING doit être émis.
        """
        body = "Produit : {{nom_produit}} | Inconnue : {{variable_inconnue}}"
        template = _make_template(category="doc1", body=body)
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(nom_produit="MonApp")

        with caplog.at_level(logging.WARNING, logger="app.services.routing_engine"):
            prompt = engine.route(row, db)

        # La variable inconnue est substituée par ""
        assert "{{variable_inconnue}}" not in prompt
        assert "{{" not in prompt

        # Le contenu connu est injecté correctement
        assert "MonApp" in prompt

        # Un WARNING a été émis pour la variable inconnue
        warning_messages = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any("variable_inconnue" in msg for msg in warning_messages), (
            "Un WARNING doit être émis pour la variable inconnue"
        )

    def test_none_value_field_replaced_by_empty_string(self, caplog):
        """
        Un champ optionnel de ExcelRowV2 ayant la valeur None doit être remplacé
        par une chaîne vide dans le prompt.
        """
        body = "Catégorie produit : {{categorie_produit}}"
        template = _make_template(category="doc1", body=body)
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        # categorie_produit est None par défaut (champ optionnel non renseigné)
        row = _make_excel_row(categorie_produit=None)

        with caplog.at_level(logging.WARNING, logger="app.services.routing_engine"):
            prompt = engine.route(row, db)

        # La variable est substituée (pas de {{ résiduel)
        assert "{{categorie_produit}}" not in prompt
        assert "{{" not in prompt

    def test_all_known_variables_injected_correctly(self):
        """
        Toutes les variables connues d'ExcelRowV2 présentes dans le template
        doivent être substituées par leurs valeurs.
        """
        body = (
            "{{nom_produit}} | {{probleme_resolu}} | {{solution_proposee}} | "
            "{{benefice_principal}} | {{appel_action}}"
        )
        template = _make_template(category="doc1", body=body)
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(
            nom_produit="Produit X",
            probleme_resolu="Problème Y",
            solution_proposee="Solution Z",
            benefice_principal="Bénéfice W",
            appel_action="Action A",
        )
        prompt = engine.route(row, db)

        assert "Produit X" in prompt
        assert "Problème Y" in prompt
        assert "Solution Z" in prompt
        assert "Bénéfice W" in prompt
        assert "Action A" in prompt
        assert "{{" not in prompt
        assert "}}" not in prompt

    def test_document0_aliases_injected(self):
        """Les alias Document 0 ({{probleme}}, {{cta}}, etc.) sont résolus."""
        body = (
            "Problème : {{probleme}} | Solution : {{solution}} | "
            "Bénéfice : {{benefice}} | CTA : {{cta}} | Plateforme : {{plateforme}}"
        )
        template = _make_template(category="doc1", body=body)
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(
            probleme_resolu="Trop de clics",
            solution_proposee="Interface simplifiée",
            benefice_principal="Gain de temps",
            appel_action="Essayez gratuitement",
            plateforme_cible="TikTok",
        )
        prompt = engine.route(row, db)

        assert "Trop de clics" in prompt
        assert "Interface simplifiée" in prompt
        assert "Gain de temps" in prompt
        assert "Essayez gratuitement" in prompt
        assert "TikTok" in prompt
        assert "{{" not in prompt

    def test_legacy_column_names_still_injected(self):
        """Les noms de colonnes legacy ({{probleme_resolu}}) restent supportés."""
        body = "{{probleme_resolu}} / {{probleme}}"
        template = _make_template(category="doc1", body=body)
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(probleme_resolu="Douleur métier")
        prompt = engine.route(row, db)

        assert prompt.count("Douleur métier") == 2

    def test_formation_linkedin_semantic_aliases_are_injected(self):
        """Les variables métier du message LinkedIn formation sont résolues."""
        body = "Formation : {{nom_formation}} | Transformation : {{transformation}}"
        template = _make_template(
            category="doc2",
            body=body,
            platform="LinkedIn",
            content_type="formation",
        )
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(
            type_contenu="formation",
            type_publication="message_linkedin",
            plateforme_cible="LinkedIn",
            nom_produit="Formation gestion de projet",
            solution_proposee="Une méthode structurée pour piloter les projets",
            duree_souhaitee=0,
        )

        prompt = engine.route(row, db)

        assert "Formation gestion de projet" in prompt
        assert "Une méthode structurée pour piloter les projets" in prompt
        assert "{{nom_formation}}" not in prompt
        assert "{{transformation}}" not in prompt

    def test_inject_variables_direct_method(self):
        """
        Test direct de _inject_variables pour vérifier la substitution des variables
        inconnues indépendamment du flux complet de route().
        """
        engine, _ = _make_routing_engine()

        body = "Connu : {{nom_produit}} | Inconnu : {{champ_inexistant}}"
        row = _make_excel_row(nom_produit="TestApp")

        result = engine._inject_variables(body, row)

        assert "TestApp" in result
        assert "{{champ_inexistant}}" not in result
        assert "{{nom_produit}}" not in result
        # La substitution par "" laisse "Inconnu : " sans valeur
        assert "Inconnu :  " in result or "Inconnu : " in result


# ---------------------------------------------------------------------------
# Test 5 — Plateforme TikTok → instructions accroche 1re seconde présentes
# ---------------------------------------------------------------------------


class TestPlatformInstructions:
    """Requirement 2.6 — Instructions spécifiques TikTok incluent 'accroche' et '1re seconde'."""

    def test_tiktok_platform_adds_accroche_instructions(self):
        """
        Pour plateforme_cible='TikTok', le prompt final doit contenir les instructions
        spécifiques TikTok : 'accroche' et '1re seconde'.
        """
        template = _make_template(
            category="doc1",
            body="Script de base pour {{nom_produit}}.",
            platform="TikTok",
        )
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(plateforme_cible="TikTok")
        prompt = engine.route(row, db)

        assert "accroche" in prompt.lower(), (
            "Le prompt TikTok doit mentionner 'accroche'"
        )
        assert "1re seconde" in prompt, (
            "Le prompt TikTok doit mentionner '1re seconde'"
        )

    def test_tiktok_platform_instructions_direct_method(self):
        """
        Test direct de _add_platform_instructions pour TikTok.
        """
        engine, _ = _make_routing_engine()
        base_prompt = "Prompt de base."

        result = engine._add_platform_instructions(base_prompt, "TikTok")

        assert "accroche" in result.lower()
        assert "1re seconde" in result
        assert base_prompt in result  # Le prompt original est conservé

    def test_facebook_platform_adds_3_seconds_instructions(self):
        """
        Pour plateforme_cible='Facebook', le prompt doit contenir
        les instructions '3 premières secondes'.
        """
        template = _make_template(
            category="doc1",
            body="Script Facebook pour {{nom_produit}}.",
            platform="Facebook",
        )
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(plateforme_cible="Facebook")
        prompt = engine.route(row, db)

        assert "3 premières secondes" in prompt or "3 premieres secondes" in prompt.lower()

    def test_linkedin_platform_adds_professional_instructions(self):
        """
        Pour plateforme_cible='LinkedIn', le prompt doit contenir
        les instructions LinkedIn (accroche 140-210 caractères, ton professionnel).
        """
        template = _make_template(
            category="doc1",
            body="Script LinkedIn pour {{nom_produit}}.",
            platform="LinkedIn",
        )
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(plateforme_cible="LinkedIn")
        prompt = engine.route(row, db)

        # Les instructions LinkedIn contiennent la mention de 140-210 caractères
        assert "140" in prompt and "210" in prompt

    def test_youtube_platform_adds_educational_instructions(self):
        """
        Pour plateforme_cible='YouTube', le prompt doit contenir
        les instructions YouTube (accroche 5 secondes, structure narrative).
        """
        template = _make_template(
            category="doc1",
            body="Script YouTube pour {{nom_produit}}.",
            platform="YouTube",
        )
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(plateforme_cible="YouTube")
        prompt = engine.route(row, db)

        # Les instructions YouTube contiennent la mention de 5 secondes
        assert "5" in prompt or "cinq" in prompt.lower()

    def test_erp_category_adds_specific_instructions(self):
        """categorie_produit=ERP doit ajouter les instructions Document 1."""
        template = _make_template(category="doc1", body="Script {{nom_produit}}.")
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(categorie_produit="ERP")
        prompt = engine.route(row, db)

        assert "ohada" in prompt.lower()

    def test_management_category_adds_specific_instructions(self):
        """categorie_formation=Gestion/Management doit ajouter les instructions Document 2."""
        template = _make_template(category="doc2", body="Formation {{nom_produit}}.")
        engine, _ = _make_routing_engine(find_for_row_return=template)
        db = _make_db()

        row = _make_excel_row(
            type_contenu="formation",
            categorie_formation="Gestion/Management",
        )
        prompt = engine.route(row, db)

        assert "leadership" in prompt.lower()
        assert "Gestion/Management" in prompt

    def test_unknown_platform_returns_prompt_unchanged(self, caplog):
        """
        Pour une plateforme inconnue, _add_platform_instructions ne doit pas
        modifier le prompt et doit émettre un WARNING.
        """
        engine, _ = _make_routing_engine()
        base_prompt = "Mon prompt de base."

        with caplog.at_level(logging.WARNING, logger="app.services.routing_engine"):
            result = engine._add_platform_instructions(base_prompt, "Instagram")

        assert result == base_prompt
        warning_messages = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any("Instagram" in msg for msg in warning_messages)


class TestDurationInstructions:
    def test_custom_duration_adds_duration_and_dynamic_scene_instructions(self):
        template = _make_template(category="doc1", body="Script pour {{nom_produit}}.")
        engine, _ = _make_routing_engine(find_for_row_return=template)

        prompt = engine.route(_make_excel_row(duree_souhaitee=90), _make_db())

        assert "90 secondes" in prompt
        assert "10 scènes" in prompt
        assert "25 mots" not in prompt
        assert "50 mots" not in prompt
        assert "100 mots" not in prompt

    def test_template_duration_is_not_duplicated(self):
        template = _make_template(
            category="doc1",
            body="Durée cible : {{duree}} secondes. Script.",
        )
        engine, _ = _make_routing_engine(find_for_row_return=template)

        prompt = engine.route(_make_excel_row(duree_souhaitee=90), _make_db())

        assert prompt.count("Durée cible") == 1
        assert "10 scènes" in prompt


# ---------------------------------------------------------------------------
# Test supplémentaire — TemplateNotFoundError levée si aucun template trouvé
# ---------------------------------------------------------------------------


class TestTemplateNotFound:
    """
    Vérifie que RoutingEngine lève TemplateNotFoundError lorsque
    PromptTemplateService retourne None.
    """

    def test_raises_template_not_found_error_when_no_template(self):
        """
        Si find_for_row retourne None, route() doit lever TemplateNotFoundError.
        """
        engine, mock_pts = _make_routing_engine(find_for_row_return=None)
        db = _make_db()

        row = _make_excel_row(
            type_contenu="logiciel",
            plateforme_cible="TikTok",
            type_publication="video",
        )

        with pytest.raises(TemplateNotFoundError) as exc_info:
            engine.route(row, db)

        err = exc_info.value
        assert err.type_contenu == "logiciel"
        assert err.plateforme == "TikTok"
        assert err.publication_type == "video"
