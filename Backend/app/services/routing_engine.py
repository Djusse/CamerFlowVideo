"""
RoutingEngine — Moteur de routage des templates (Pipeline V2).

Sélectionne le template de prompt adapté à chaque ligne Excel, injecte les
variables, puis adapte le prompt final selon la plateforme cible, la durée
souhaitée et la catégorie de contenu.

Matrice de routage :
    type_contenu=logiciel                                    → doc1
    type_contenu=formation                                   → doc2
    type_contenu=branding_entreprise/branding_projet/
                branding_equipe/educatif                     → doc3

Adaptations :
    plateforme_cible=TikTok    → accroche dès la 1re seconde, rythme soutenu
    plateforme_cible=Facebook  → accroche dans les 3 premières secondes,
                                  sous-titres indispensables
    plateforme_cible=LinkedIn  → ton professionnel, accroche 140-210 chars

    duree_souhaitee=15  → script ~25 mots
    duree_souhaitee=30  → script ~50 mots
    duree_souhaitee=60  → script ~100 mots

    categorie_produit ou categorie_formation renseignées → instructions
    supplémentaires ajoutées au prompt.

Injection de variables :
    Regex ``\\{\\{(\\w+)\\}\\}`` sur template.body.
    Si la valeur est absente de la ligne Excel → substitution par chaîne vide
    + log WARNING.
"""

import logging
import re
from dataclasses import asdict, fields
from typing import Optional

from sqlalchemy.orm import Session

from app.models.prompt_template import PromptTemplate
from app.services.excel_importer import ExcelRowV2
from app.services.prompt_template_service import PromptTemplateService

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constantes — instructions d'adaptation par plateforme
# ---------------------------------------------------------------------------

_PLATFORM_INSTRUCTIONS: dict = {
    "TikTok": (
        "\n\n---\n"
        "Instructions spécifiques TikTok :\n"
        "- L'accroche doit captiver dès la 1re seconde "
        "(question choc, statistique surprenante ou affirmation audacieuse).\n"
        "- Adopte un rythme soutenu et dynamique tout au long du script.\n"
        "- Phrases très courtes (5 à 8 mots par segment), ton direct et percutant.\n"
    ),
    "Facebook": (
        "\n\n---\n"
        "Instructions spécifiques Facebook :\n"
        "- L'accroche doit se faire dans les 3 premières secondes "
        "(problème concret et universel).\n"
        "- Les sous-titres sont indispensables : chaque phrase doit être "
        "autonome et compréhensible à la seule lecture.\n"
        "- Ton accessible, rassurant, proche du quotidien professionnel.\n"
    ),
    "LinkedIn": (
        "\n\n---\n"
        "Instructions spécifiques LinkedIn :\n"
        "- L'accroche initiale doit comporter entre 140 et 210 caractères : "
        "formuler clairement le problème résolu.\n"
        "- Ton professionnel, factuel et orienté résultats (ROI, gain de temps, "
        "réduction d'erreurs).\n"
        "- Phrases complètes et structurées, sans jargon inutile.\n"
    ),
}

# ---------------------------------------------------------------------------
# Constantes — instructions d'adaptation par durée
# ---------------------------------------------------------------------------

_DURATION_INSTRUCTIONS: dict = {
    15: (
        "\n\n---\n"
        "Contrainte de durée :\n"
        "Le script doit être court : environ 25 mots au total (vidéo de 15 secondes).\n"
    ),
    30: (
        "\n\n---\n"
        "Contrainte de durée :\n"
        "Le script doit être concis : environ 50 mots au total (vidéo de 30 secondes).\n"
    ),
    60: (
        "\n\n---\n"
        "Contrainte de durée :\n"
        "Le script doit être développé : environ 100 mots au total (vidéo de 60 secondes).\n"
    ),
}

# Regex compilée pour détecter les variables {{variable}}
_VAR_RE = re.compile(r"\{\{(\w+)\}\}")


# ---------------------------------------------------------------------------
# Exception dédiée
# ---------------------------------------------------------------------------

class TemplateNotFoundError(Exception):
    """Levée quand aucun template n'est trouvé pour une ligne Excel donnée."""

    def __init__(self, type_contenu: str, plateforme: str, publication_type: str) -> None:
        self.type_contenu = type_contenu
        self.plateforme = plateforme
        self.publication_type = publication_type
        super().__init__(
            f"Aucun template trouvé pour type_contenu={type_contenu!r}, "
            f"plateforme={plateforme!r}, publication_type={publication_type!r}."
        )


# ---------------------------------------------------------------------------
# RoutingEngine
# ---------------------------------------------------------------------------

class RoutingEngine:
    """
    Orchestre la sélection du template, l'injection des variables et les
    adaptations contextuelles pour produire le prompt final.

    Args:
        prompt_template_service: Service de gestion des PromptTemplate.
    """

    def __init__(self, prompt_template_service: PromptTemplateService) -> None:
        self._pts = prompt_template_service

    # ------------------------------------------------------------------
    # Point d'entrée public
    # ------------------------------------------------------------------

    def route(self, row: ExcelRowV2, db: Session) -> str:
        """
        Assemble le prompt final à partir d'une ligne Excel validée.

        Étapes :
        1. Sélectionner le template selon type_contenu / plateforme / publication_type
        2. Injecter les variables {{variable}} avec les valeurs de la ligne
        3. Ajouter les instructions de plateforme
        4. Ajouter les instructions de durée
        5. Ajouter les instructions de catégorie (si categorie_produit ou
           categorie_formation est renseignée)

        Args:
            row: Ligne Excel validée.
            db:  Session SQLAlchemy active.

        Returns:
            Texte du prompt final, prêt à être soumis à l'AI_Service.

        Raises:
            TemplateNotFoundError: Aucun template ne correspond à la ligne.
        """
        template = self._select_template(row, db)

        prompt = self._inject_variables(template.body, row)
        prompt = self._add_platform_instructions(prompt, row.plateforme_cible)
        prompt = self._add_duration_instructions(prompt, row.duree_souhaitee)
        prompt = self._add_category_instructions(prompt, row)

        logger.info(
            "route : prompt assemblé pour id_video=%r (template=%r, %d chars)",
            row.id_video,
            template.name,
            len(prompt),
        )
        return prompt

    # ------------------------------------------------------------------
    # Méthodes internes
    # ------------------------------------------------------------------

    def _select_template(self, row: ExcelRowV2, db: Session) -> PromptTemplate:
        """
        Sélectionne le PromptTemplate correspondant à la ligne.

        Delègue à PromptTemplateService.find_for_row qui gère les priorités
        (plateforme spécifique > "all").

        Raises:
            TemplateNotFoundError: si aucun template ne correspond.
        """
        template: Optional[PromptTemplate] = self._pts.find_for_row(
            db=db,
            type_contenu=row.type_contenu,
            plateforme=row.plateforme_cible,
            publication_type=row.type_publication,
        )

        if template is None:
            raise TemplateNotFoundError(
                type_contenu=row.type_contenu,
                plateforme=row.plateforme_cible,
                publication_type=row.type_publication,
            )

        logger.debug(
            "_select_template : id=%s name=%r pour type_contenu=%r",
            template.id,
            template.name,
            row.type_contenu,
        )
        return template

    def _inject_variables(self, template_body: str, row: ExcelRowV2) -> str:
        """
        Remplace toutes les occurrences ``{{variable}}`` dans *template_body*
        par la valeur de l'attribut correspondant dans *row*.

        - Si l'attribut existe sur ExcelRowV2 ET n'est pas vide → valeur utilisée.
        - Sinon → substitution par chaîne vide + log WARNING.

        Args:
            template_body: Corps du template (peut contenir des ``{{var}}``)
            row: Ligne Excel validée.

        Returns:
            Corps du template avec toutes les variables substituées.
        """
        # Construire un dictionnaire nom_attribut → valeur_str depuis la ligne
        row_values: dict = {}
        for f in fields(row):
            val = getattr(row, f.name, None)
            if val is None:
                row_values[f.name] = ""
            else:
                row_values[f.name] = str(val).strip()

        def _replace(match: re.Match) -> str:
            var_name = match.group(1)
            value = row_values.get(var_name)
            if value is None:
                # Variable inconnue — non présente sur ExcelRowV2
                logger.warning(
                    "_inject_variables : variable {{%s}} absente de ExcelRowV2 "
                    "(id_video=%r) — substituée par chaîne vide.",
                    var_name,
                    row.id_video,
                )
                return ""
            if value == "":
                # Attribut connu mais vide (valeur None ou chaîne vide dans la ligne)
                logger.warning(
                    "_inject_variables : variable {{%s}} vide dans la ligne "
                    "(id_video=%r) — substituée par chaîne vide.",
                    var_name,
                    row.id_video,
                )
            return value

        result = _VAR_RE.sub(_replace, template_body)
        return result

    def _add_platform_instructions(self, prompt: str, platform: str) -> str:
        """
        Ajoute les instructions spécifiques à la plateforme à la fin du prompt.

        Plateformes gérées : TikTok, Facebook, LinkedIn.
        Si la plateforme est inconnue, le prompt est retourné tel quel avec un
        log WARNING.

        Args:
            prompt:   Prompt en cours d'assemblage.
            platform: Valeur de plateforme_cible (ex: "TikTok").

        Returns:
            Prompt enrichi des instructions de plateforme.
        """
        instruction = _PLATFORM_INSTRUCTIONS.get(platform)
        if instruction is None:
            logger.warning(
                "_add_platform_instructions : plateforme inconnue %r — "
                "aucune instruction ajoutée.",
                platform,
            )
            return prompt
        return prompt + instruction

    def _add_duration_instructions(self, prompt: str, duration_sec: int) -> str:
        """
        Ajoute les instructions de contrainte de durée à la fin du prompt.

        Mapping :
            15 s → ~25 mots
            30 s → ~50 mots
            60 s → ~100 mots

        Si la durée n'est pas dans le mapping (ex: 0 pour message_linkedin),
        le prompt est retourné tel quel.

        Args:
            prompt:       Prompt en cours d'assemblage.
            duration_sec: Valeur numérique de duree_souhaitee.

        Returns:
            Prompt enrichi des instructions de durée.
        """
        instruction = _DURATION_INSTRUCTIONS.get(duration_sec)
        if instruction is None:
            logger.debug(
                "_add_duration_instructions : durée %d s non mappée — "
                "aucune instruction ajoutée.",
                duration_sec,
            )
            return prompt
        return prompt + instruction

    def _add_category_instructions(self, prompt: str, row: ExcelRowV2) -> str:
        """
        Ajoute des instructions supplémentaires si ``categorie_produit`` ou
        ``categorie_formation`` est renseignée dans la ligne.

        Ces instructions précisent à l'IA le secteur d'activité spécifique
        afin d'adapter le vocabulaire et les exemples.

        Args:
            prompt: Prompt en cours d'assemblage.
            row:    Ligne Excel validée.

        Returns:
            Prompt enrichi des instructions de catégorie (ou prompt original
            si aucune catégorie n'est renseignée).
        """
        categories_found: list = []

        if row.categorie_produit and row.categorie_produit.strip():
            categories_found.append(("produit", row.categorie_produit.strip()))

        if row.categorie_formation and row.categorie_formation.strip():
            categories_found.append(("formation", row.categorie_formation.strip()))

        if not categories_found:
            return prompt

        lines = ["\n\n---", "Instructions supplémentaires de catégorie :"]
        for kind, value in categories_found:
            if kind == "produit":
                lines.append(
                    f"- Ce contenu concerne la catégorie de produit : « {value} ». "
                    "Adapte le vocabulaire, les exemples et le ton à ce secteur spécifique."
                )
            else:  # formation
                lines.append(
                    f"- Cette formation appartient à la catégorie : « {value} ». "
                    "Oriente le script vers les enjeux et les attentes propres à ce domaine."
                )
        lines.append("")

        instruction = "\n".join(lines)
        logger.debug(
            "_add_category_instructions : %d catégorie(s) ajoutée(s) au prompt "
            "(id_video=%r).",
            len(categories_found),
            row.id_video,
        )
        return prompt + instruction
