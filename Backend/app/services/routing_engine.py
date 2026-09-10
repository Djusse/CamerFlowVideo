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
    plateforme_cible=YouTube   → accroche dans les 5 secondes, structure narrative

    duree_souhaitee     → durée cible et nombre de scènes calculé dynamiquement

    categorie_produit ou categorie_formation renseignées → instructions
    supplémentaires ajoutées au prompt.

Injection de variables :
    Regex ``\\{\\{(\\w+)\\}\\}`` sur template.body.
    Si la valeur est absente de la ligne Excel → substitution par chaîne vide
    + log WARNING.
"""

import logging
import re
from datetime import datetime
from dataclasses import fields
from typing import Dict, Optional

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
    "YouTube": (
        "\n\n---\n"
        "Instructions spécifiques YouTube :\n"
        "- L'accroche doit captiver dans les 5 premières secondes "
        "(question engageante, promesse de valeur ou curiosity gap).\n"
        "- Structure narrative claire : Problème → Solution → Bénéfice → Call-to-action.\n"
        "- Ton éducatif et informatif, optimisé pour la rétention.\n"
        "- Phrases de longueur moyenne (8-12 mots), expliquant clairement le concept.\n"
    ),
}

# Regex compilée pour détecter les variables {{variable}}
_VAR_RE = re.compile(r"\{\{(\w+)\}\}")

# Champs ExcelRowV2 exclus de l'injection directe
_METADATA_FIELDS = frozenset({"row_number", "warnings"})

# Alias Document 0 (nom template → attribut ExcelRowV2)
_VAR_ALIASES: Dict[str, str] = {
    "plateforme": "plateforme_cible",
    "duree": "duree_souhaitee",
    # Document 2 — les templates formation utilisent les termes métier
    # ``nom_formation`` et ``transformation`` alors que le schéma Excel
    # conserve les colonnes génériques ``nom_produit`` et ``solution_proposee``.
    "nom_formation": "nom_produit",
    "transformation": "solution_proposee",
    "probleme": "probleme_resolu",
    "solution": "solution_proposee",
    "benefice": "benefice_principal",
    "preuve": "preuve_chiffree",
    "temoignage": "temoignage_client",
    "differentiant": "argument_differenciant",
    "ton": "ton_souhaite",
    "hashtags": "hashtags_suggeres",
    "image_url": "url_image_illustration",
    "date_pub": "date_publication",
    "cta": "appel_action",
}

# Instructions par catégorie produit (Document 1)
_CATEGORIE_PRODUIT_INSTRUCTIONS: Dict[str, str] = {
    "ERP": (
        "Insister sur la réduction des coûts administratifs, la conformité "
        "(normes OHADA, fiscalité), la sécurisation des données (clôture "
        "informatique, invariants) et la traçabilité des opérations. Mettre "
        "en avant la baisse des stocks et des délais de facturation."
    ),
    "Securite/Risques": (
        "Insister sur les menaces réelles (fraude, vols, accidents, départs "
        "de ressources). Mettre en avant le « pack minimal relatif au risque "
        "RH » et les mécanismes de détection de fraudes. Souligner "
        "l'importance de la cartographie des risques et des audits."
    ),
    "CRM": (
        "Insister sur la relation client, le suivi commercial, la "
        "productivité des équipes ventes et la visibilité sur le pipeline."
    ),
    "Tracking": (
        "Mettre en avant un cas d'usage concret (ex. : réduction des délais "
        "de transit). Souligner l'impact sur la sécurisation des recettes et "
        "la géolocalisation en temps réel."
    ),
    "Framework": (
        "Insister sur la rapidité de développement (réduction de 90 % des "
        "délais), la réduction de la maintenance (80 %), l'indépendance "
        "technologique (multi-bases de données, multi-OS), la Business "
        "Intelligence intégrée et la sécurité (OWASP). Mentionner le "
        "« no-code/low-code » et la génération d'applications rapide."
    ),
    "Gestion_metier": (
        "Adapter au domaine métier visé. Mettre en avant la promesse de "
        "rentabilité, la réduction des files d'attente et la simplification "
        "des processus spécifiques au secteur."
    ),
    "Autre": (
        "Adapter le vocabulaire, les exemples et le ton au contexte précis "
        "du logiciel présenté."
    ),
}

# Instructions par catégorie formation (Document 2)
_CATEGORIE_FORMATION_INSTRUCTIONS: Dict[str, str] = {
    "Technique": (
        "Insister sur l'acquisition de compétences opérationnelles concrètes. "
        "Mettre en avant les cas pratiques et les exercices réels. Valoriser "
        "la certification obtenue si disponible. Ton : technique mais accessible."
    ),
    "Gestion/Management": (
        "Insister sur la prise de décision, le leadership, la gestion "
        "d'équipe et la stratégie. Mettre en avant la carrière et "
        "l'évolution professionnelle. Citer des mises en situation concrètes. "
        "Ton : stratégique et inspirant."
    ),
    "Bureautique": (
        "Insister sur le gain de temps quotidien, l'automatisation des "
        "tâches répétitives et la réduction des erreurs. Montrer des exemples "
        "avant/après. Ton : pratique et rassurant."
    ),
    "Productivite": (
        "Insister sur le gain de temps quotidien, l'automatisation des "
        "tâches répétitives et la réduction des erreurs. Montrer des exemples "
        "avant/après. Ton : pratique et rassurant."
    ),
    "Dactylographie": (
        "Insister sur l'employabilité, la vitesse d'exécution et la réduction "
        "de la fatigue. Mettre en avant la progression mesurable (ex. : mots "
        "par minute). Ton : motivant et accessible à tous."
    ),
    "Autre": (
        "Adapter l'instruction au contexte indiqué. Privilégier l'aspect "
        "transformation et l'accessibilité."
    ),
}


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
        prompt = self._add_duration_and_scene_instructions(prompt, row.duree_souhaitee)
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

    def _build_variable_map(self, row: ExcelRowV2) -> Dict[str, str]:
        """
        Construit la map complète des variables injectables pour une ligne.

        Inclut :
        - tous les attributs ExcelRowV2 (noms de colonnes Document 0)
        - les alias Document 0 (ex. ``probleme`` → ``probleme_resolu``)
        """
        row_values: Dict[str, str] = {}

        for f in fields(row):
            if f.name in _METADATA_FIELDS:
                continue
            val = getattr(row, f.name, None)
            if val is None:
                row_values[f.name] = ""
            elif isinstance(val, datetime):
                if val.hour or val.minute or val.second:
                    row_values[f.name] = val.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    row_values[f.name] = val.strftime("%Y-%m-%d")
            else:
                row_values[f.name] = str(val).strip()

        for alias, field_name in _VAR_ALIASES.items():
            row_values[alias] = row_values.get(field_name, "")

        return row_values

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
        row_values = self._build_variable_map(row)

        def _replace(match: re.Match) -> str:
            var_name = match.group(1)
            if var_name not in row_values:
                logger.warning(
                    "_inject_variables : variable {{%s}} absente de la map "
                    "(id_video=%r) — substituée par chaîne vide.",
                    var_name,
                    row.id_video,
                )
                return ""
            value = row_values[var_name]
            if value == "":
                logger.warning(
                    "_inject_variables : variable {{%s}} vide dans la ligne "
                    "(id_video=%r) — substituée par chaîne vide.",
                    var_name,
                    row.id_video,
                )
            return value

        return _VAR_RE.sub(_replace, template_body)

    def _add_platform_instructions(self, prompt: str, platform: str) -> str:
        """
        Ajoute les instructions spécifiques à la plateforme à la fin du prompt.

        Plateformes gérées : TikTok, Facebook, LinkedIn, YouTube.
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

    def _add_duration_and_scene_instructions(self, prompt: str, duration_sec: int) -> str:
        """Ajoute les consignes interactives manquantes au template Excel.

        Les templates restent éditables par les administrateurs. Pour éviter de
        créer deux contraintes concurrentes, la durée n'est ajoutée que si le
        template final ne la mentionne pas déjà. Le nombre de scènes est calculé
        comme dans le mode interactif Gemini, sans imposer de nombre de mots.

        Le format de sortie des templates vidéo étant un tableau JSON de scènes,
        la consigne de découpage (avec le nombre exact) est toujours fournie tant
        que le template n'impose pas déjà un nombre de scènes explicite. Sinon,
        les vidéos Excel retomberaient sur une seule scène.
        """
        if duration_sec <= 0:
            return prompt

        scenes_count = max(2, min(int(duration_sec / 4), 10))
        additions = []

        if not re.search(r"\b\d+(?:[.,]\d+)?\s*secondes?\b|durée\s*(?:cible|totale)", prompt, re.IGNORECASE):
            additions.append(f"- Durée totale cible : {duration_sec} secondes.")

        # Un nombre de scènes explicite dans le template prime sur le calcul.
        if not re.search(r"\b\d+\s*sc[eè]nes?\b", prompt, re.IGNORECASE):
            additions.append(
                f"- Découpe le script en environ {scenes_count} scènes pour couvrir "
                f"la durée totale de {duration_sec} secondes, et renvoie-les dans "
                f"le tableau JSON \"scenes\"."
            )

        if not additions:
            return prompt

        return prompt + "\n\n---\nInstructions de durée et de découpage :\n" + "\n".join(additions) + "\n"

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
                specific = _CATEGORIE_PRODUIT_INSTRUCTIONS.get(value)
                if specific:
                    lines.append(
                        f"- Catégorie produit « {value} » : {specific}"
                    )
                else:
                    lines.append(
                        f"- Ce contenu concerne la catégorie de produit : "
                        f"« {value} ». Adapte le vocabulaire, les exemples et "
                        f"le ton à ce secteur spécifique."
                    )
            else:
                specific = _CATEGORIE_FORMATION_INSTRUCTIONS.get(value)
                if specific:
                    lines.append(
                        f"- Catégorie formation « {value} » : {specific}"
                    )
                else:
                    lines.append(
                        f"- Cette formation appartient à la catégorie : "
                        f"« {value} ». Oriente le script vers les enjeux et "
                        f"les attentes propres à ce domaine."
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
