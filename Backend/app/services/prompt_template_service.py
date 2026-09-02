"""
Service de gestion des templates de prompts (Pipeline V2).

Ce module gère le cycle de vie complet des PromptTemplate :
- Consultation (liste, détail)
- Modification du body (éditable par l'admin)
- Réinitialisation vers le contenu par défaut
- Routage vers le bon template pour une ligne Excel
- Seeding des 9 templates par défaut au démarrage (3 docs × 3 plateformes)
"""

import logging
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.prompt_template import PromptTemplate

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constantes — corps des templates par défaut (seeds initiaux)
# ---------------------------------------------------------------------------

# ── Document 1 : Logiciel ─────────────────────────────────────────────────

_DOC1_TIKTOK_BODY = """\
Tu es un expert en création de contenus viraux TikTok pour des logiciels professionnels.
Rédige un script vidéo court et percutant pour TikTok basé sur ces informations :

Logiciel : {{nom_produit}}
Problème résolu : {{probleme_resolu}}
Solution apportée : {{solution_proposee}}
Bénéfice principal : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes TikTok :
- L'accroche doit captiver dès la 1re seconde (question choc, statistique surprenante ou affirmation audacieuse)
- Rythme soutenu et dynamique, phrases courtes (5 à 8 mots maximum par segment)
- Ton conversationnel et direct, vouvoiement ou tutoiement selon la cible
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement (pas de didascalies), prêt pour le TTS

Génère le script maintenant.
"""

_DOC1_FACEBOOK_BODY = """\
Tu es un expert en création de contenus Facebook pour des logiciels professionnels.
Rédige un script vidéo engageant pour Facebook basé sur ces informations :

Logiciel : {{nom_produit}}
Problème résolu : {{probleme_resolu}}
Solution apportée : {{solution_proposee}}
Bénéfice principal : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes Facebook :
- L'accroche doit se faire dans les 3 premières secondes (problème concret et universel)
- Les sous-titres sont indispensables : chaque phrase doit être autonome à la lecture
- Ton accessible et rassurant, voix proche du quotidien professionnel
- Intégrer une preuve sociale ou un chiffre de crédibilité si pertinent
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement, prêt pour le TTS

Génère le script maintenant.
"""

_DOC1_LINKEDIN_BODY = """\
Tu es un expert en communication LinkedIn B2B pour des éditeurs de logiciels.
Rédige un script vidéo professionnel pour LinkedIn basé sur ces informations :

Logiciel : {{nom_produit}}
Problème résolu : {{probleme_resolu}}
Solution apportée : {{solution_proposee}}
Bénéfice principal : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes LinkedIn :
- Accroche initiale de 140 à 210 caractères maximum : formuler clairement le problème résolu
- Ton professionnel, factuel et orienté résultats (ROI, gain de temps, réduction d'erreurs)
- Mettre en avant la valeur métier et les cas d'usage concrets
- Pas de jargon inutile, phrases complètes et structurées
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement, prêt pour le TTS

Génère le script maintenant.
"""

# ── Document 2 : Formation ────────────────────────────────────────────────

_DOC2_TIKTOK_BODY = """\
Tu es un expert en création de contenus TikTok pour des organismes de formation.
Rédige un script vidéo motivant et accrocheur pour TikTok basé sur ces informations :

Formation : {{nom_produit}}
Problème résolu : {{probleme_resolu}}
Ce que vous allez apprendre : {{solution_proposee}}
Résultat attendu : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes TikTok :
- L'accroche doit questionner ou provoquer dès la 1re seconde (« Tu veux vraiment… ? »)
- Rythme soutenu, phrases courtes et énergiques, vocabulaire inspirant
- Mettre en avant la transformation personnelle ou professionnelle apportée par la formation
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement, prêt pour le TTS

Génère le script maintenant.
"""

_DOC2_FACEBOOK_BODY = """\
Tu es un expert en marketing de formation sur Facebook.
Rédige un script vidéo convaincant pour Facebook basé sur ces informations :

Formation : {{nom_produit}}
Problème résolu : {{probleme_resolu}}
Ce que vous allez apprendre : {{solution_proposee}}
Résultat attendu : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes Facebook :
- L'accroche dans les 3 premières secondes doit toucher un douleur réelle des apprenants
- Sous-titres indispensables : chaque phrase lisible de façon autonome
- Ton chaleureux et encourageant, proche de la pédagogie bienveillante
- Inclure un exemple concret de transformation (avant/après)
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement, prêt pour le TTS

Génère le script maintenant.
"""

_DOC2_LINKEDIN_BODY = """\
Tu es un expert en communication LinkedIn pour des organismes de formation professionnelle.
Rédige un script vidéo crédible et orienté développement des compétences pour LinkedIn :

Formation : {{nom_produit}}
Problème résolu : {{probleme_resolu}}
Ce que vous allez apprendre : {{solution_proposee}}
Résultat attendu : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes LinkedIn :
- Accroche initiale de 140 à 210 caractères : problème professionnel précis et reconnaissable
- Insister sur le ROI de la montée en compétence (productivité, employabilité, avancement)
- Ton professionnel, pédagogique, basé sur des faits
- Mentionner si possible une certification ou un programme reconnu
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement, prêt pour le TTS

Génère le script maintenant.
"""

# ── Document 3 : Branding / Éducatif ──────────────────────────────────────

_DOC3_TIKTOK_BODY = """\
Tu es un expert en contenus TikTok pour la communication de marque et l'éducation.
Rédige un script vidéo créatif et identitaire pour TikTok basé sur ces informations :

Entreprise / Projet / Équipe : {{nom_produit}}
Message clé : {{probleme_resolu}}
Notre approche : {{solution_proposee}}
Ce qui nous distingue : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes TikTok :
- L'accroche doit surprendre ou intriguer dès la 1re seconde (fait méconnu, chiffre inattendu)
- Rythme soutenu, phrases courtes, ton authentique et ancré dans la réalité de l'équipe
- Humaniser la marque : montrer les valeurs, les personnes, les coulisses
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement, prêt pour le TTS

Génère le script maintenant.
"""

_DOC3_FACEBOOK_BODY = """\
Tu es un expert en communication de marque sur Facebook pour entreprises et équipes.
Rédige un script vidéo engageant pour Facebook basé sur ces informations :

Entreprise / Projet / Équipe : {{nom_produit}}
Message clé : {{probleme_resolu}}
Notre approche : {{solution_proposee}}
Ce qui nous distingue : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes Facebook :
- L'accroche dans les 3 premières secondes doit créer un sentiment d'appartenance ou de curiosité
- Sous-titres indispensables : chaque phrase lisible de façon autonome
- Ton humain, sincère et engageant, qui invite au partage et aux commentaires
- Raconter une histoire courte (storytelling de marque ou de projet)
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement, prêt pour le TTS

Génère le script maintenant.
"""

_DOC3_LINKEDIN_BODY = """\
Tu es un expert en communication institutionnelle LinkedIn pour entreprises et équipes.
Rédige un script vidéo professionnel et inspirant pour LinkedIn basé sur ces informations :

Entreprise / Projet / Équipe : {{nom_produit}}
Message clé : {{probleme_resolu}}
Notre approche : {{solution_proposee}}
Ce qui nous distingue : {{benefice_principal}}
Appel à l'action : {{appel_action}}

Contraintes LinkedIn :
- Accroche initiale de 140 à 210 caractères : positionnement clair et valeur différenciante
- Ton professionnel, ambitieux et ancré dans les valeurs de l'organisation
- Mettre en avant l'impact social, économique ou technologique de l'entreprise / équipe
- Formuler un message de vision ou d'expertise reconnu par les pairs
- Terminer par l'appel à l'action fourni
- Format de sortie : script narré uniquement, prêt pour le TTS

Génère le script maintenant.
"""

# ---------------------------------------------------------------------------
# Matrice de seed : 9 templates (3 docs × 3 plateformes)
# ---------------------------------------------------------------------------

# Chaque entrée est un dict prêt à être passé à PromptTemplate(**entry)
_DEFAULT_TEMPLATES: List[dict] = [
    # ── Document 1 — Logiciel ──────────────────────────────────────────
    {
        "name": "Document 1 — Logiciel × TikTok",
        "category": "doc1",
        "content_type": "logiciel",
        "platform": "TikTok",
        "publication_type": "all",
        "body": _DOC1_TIKTOK_BODY,
        "default_body": _DOC1_TIKTOK_BODY,
    },
    {
        "name": "Document 1 — Logiciel × Facebook",
        "category": "doc1",
        "content_type": "logiciel",
        "platform": "Facebook",
        "publication_type": "all",
        "body": _DOC1_FACEBOOK_BODY,
        "default_body": _DOC1_FACEBOOK_BODY,
    },
    {
        "name": "Document 1 — Logiciel × LinkedIn",
        "category": "doc1",
        "content_type": "logiciel",
        "platform": "LinkedIn",
        "publication_type": "all",
        "body": _DOC1_LINKEDIN_BODY,
        "default_body": _DOC1_LINKEDIN_BODY,
    },
    # ── Document 2 — Formation ────────────────────────────────────────
    {
        "name": "Document 2 — Formation × TikTok",
        "category": "doc2",
        "content_type": "formation",
        "platform": "TikTok",
        "publication_type": "all",
        "body": _DOC2_TIKTOK_BODY,
        "default_body": _DOC2_TIKTOK_BODY,
    },
    {
        "name": "Document 2 — Formation × Facebook",
        "category": "doc2",
        "content_type": "formation",
        "platform": "Facebook",
        "publication_type": "all",
        "body": _DOC2_FACEBOOK_BODY,
        "default_body": _DOC2_FACEBOOK_BODY,
    },
    {
        "name": "Document 2 — Formation × LinkedIn",
        "category": "doc2",
        "content_type": "formation",
        "platform": "LinkedIn",
        "publication_type": "all",
        "body": _DOC2_LINKEDIN_BODY,
        "default_body": _DOC2_LINKEDIN_BODY,
    },
    # ── Document 3 — Branding / Éducatif ─────────────────────────────
    {
        "name": "Document 3 — Branding/Éducatif × TikTok",
        "category": "doc3",
        "content_type": "all",
        "platform": "TikTok",
        "publication_type": "all",
        "body": _DOC3_TIKTOK_BODY,
        "default_body": _DOC3_TIKTOK_BODY,
    },
    {
        "name": "Document 3 — Branding/Éducatif × Facebook",
        "category": "doc3",
        "content_type": "all",
        "platform": "Facebook",
        "publication_type": "all",
        "body": _DOC3_FACEBOOK_BODY,
        "default_body": _DOC3_FACEBOOK_BODY,
    },
    {
        "name": "Document 3 — Branding/Éducatif × LinkedIn",
        "category": "doc3",
        "content_type": "all",
        "platform": "LinkedIn",
        "publication_type": "all",
        "body": _DOC3_LINKEDIN_BODY,
        "default_body": _DOC3_LINKEDIN_BODY,
    },
]

# Ensembles de type_contenu mappés vers chaque catégorie de document
_DOC3_CONTENT_TYPES = frozenset(
    {"branding_entreprise", "branding_projet", "branding_equipe", "educatif"}
)


def _category_for_content_type(type_contenu: str) -> Optional[str]:
    """Retourne la catégorie (doc1/doc2/doc3) correspondant au type_contenu."""
    if type_contenu == "logiciel":
        return "doc1"
    if type_contenu == "formation":
        return "doc2"
    if type_contenu in _DOC3_CONTENT_TYPES:
        return "doc3"
    return None


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class PromptTemplateService:
    """
    Service CRUD + logique métier pour les PromptTemplate du Pipeline V2.

    Toutes les méthodes reçoivent la session SQLAlchemy en premier argument
    afin de rester compatibles avec l'injection de dépendances FastAPI.
    """

    # ------------------------------------------------------------------
    # Lecture
    # ------------------------------------------------------------------

    def get_all(self, db: Session) -> List[PromptTemplate]:
        """Retourne tous les templates triés par catégorie puis par plateforme."""
        return (
            db.query(PromptTemplate)
            .order_by(PromptTemplate.category, PromptTemplate.platform)
            .all()
        )

    def get_by_id(self, db: Session, template_id: str) -> Optional[PromptTemplate]:
        """Retourne le template identifié par *template_id*, ou None s'il est absent."""
        return db.query(PromptTemplate).filter(PromptTemplate.id == template_id).first()

    # ------------------------------------------------------------------
    # Écriture
    # ------------------------------------------------------------------

    def update(self, db: Session, template_id: str, new_body: str) -> PromptTemplate:
        """
        Met à jour le champ ``body`` du template et rafraîchit ``updated_at``.

        Raises:
            ValueError: si le template est introuvable.
        """
        template = self.get_by_id(db, template_id)
        if template is None:
            raise ValueError(f"PromptTemplate introuvable : id={template_id!r}")

        template.body = new_body
        # updated_at est géré automatiquement par onupdate, mais on force le flush
        db.add(template)
        db.commit()
        db.refresh(template)
        logger.info(
            "PromptTemplate mis à jour : id=%s name=%r platform=%r",
            template.id,
            template.name,
            template.platform,
        )
        return template

    def reset(self, db: Session, template_id: str) -> PromptTemplate:
        """
        Restaure ``body`` à partir de ``default_body`` (seed initial immuable).

        Raises:
            ValueError: si le template est introuvable.
        """
        template = self.get_by_id(db, template_id)
        if template is None:
            raise ValueError(f"PromptTemplate introuvable : id={template_id!r}")

        template.body = template.default_body
        db.add(template)
        db.commit()
        db.refresh(template)
        logger.info(
            "PromptTemplate réinitialisé : id=%s name=%r",
            template.id,
            template.name,
        )
        return template

    # ------------------------------------------------------------------
    # Routage
    # ------------------------------------------------------------------

    def find_for_row(
        self,
        db: Session,
        type_contenu: str,
        plateforme: str,
        publication_type: str,
    ) -> Optional[PromptTemplate]:
        """
        Sélectionne le PromptTemplate le plus spécifique pour une ligne Excel.

        Priorité de sélection (ordre décroissant de spécificité) :
        1. Correspondance exacte sur la plateforme ET le type de publication
        2. Correspondance exacte sur la plateforme, publication_type="all"
        3. platform="all", correspondance exacte sur le type de publication
        4. platform="all" ET publication_type="all"

        La catégorie (doc1/doc2/doc3) est déterminée par *type_contenu* ; pour
        doc3, on cherche d'abord un template avec ``content_type="all"`` car
        tous les sous-types branding/educatif partagent le même template.
        """
        category = _category_for_content_type(type_contenu)
        if category is None:
            logger.warning(
                "find_for_row : type_contenu inconnu %r, aucun template sélectionné",
                type_contenu,
            )
            return None

        base_query = db.query(PromptTemplate).filter(PromptTemplate.category == category)

        # Contenu exact ou "all" pour doc3
        content_type_candidates = [type_contenu]
        if category == "doc3":
            content_type_candidates.append("all")

        def _query_with_filters(platform_filter: str, pub_type_filter: str) -> Optional[PromptTemplate]:
            return (
                base_query
                .filter(
                    PromptTemplate.content_type.in_(content_type_candidates),
                    PromptTemplate.platform == platform_filter,
                    PromptTemplate.publication_type == pub_type_filter,
                )
                .first()
            )

        def _query_platform_any_pub(platform_filter: str) -> Optional[PromptTemplate]:
            return (
                base_query
                .filter(
                    PromptTemplate.content_type.in_(content_type_candidates),
                    PromptTemplate.platform == platform_filter,
                    PromptTemplate.publication_type.in_([publication_type, "all"]),
                )
                .order_by(
                    # priorité : pub type exact avant "all"
                    PromptTemplate.publication_type.desc()
                )
                .first()
            )

        # 1re tentative : plateforme spécifique
        template = _query_platform_any_pub(plateforme)
        if template is not None:
            logger.debug(
                "Template sélectionné (plateforme spécifique) : id=%s name=%r",
                template.id,
                template.name,
            )
            return template

        # 2e tentative : fallback platform="all"
        template = _query_platform_any_pub("all")
        if template is not None:
            logger.debug(
                "Template sélectionné (fallback platform=all) : id=%s name=%r",
                template.id,
                template.name,
            )
            return template

        logger.warning(
            "Aucun template trouvé pour type_contenu=%r plateforme=%r publication_type=%r",
            type_contenu,
            plateforme,
            publication_type,
        )
        return None

    # ------------------------------------------------------------------
    # Seed au démarrage
    # ------------------------------------------------------------------

    def seed_defaults(self, db: Session) -> None:
        """
        Insère les 9 templates par défaut si la table ``prompt_templates`` est vide.

        Cette méthode est idempotente : un second appel ne crée aucun doublon.
        Elle est destinée à être appelée dans le bloc ``lifespan`` de ``main.py``
        après ``init_db()``.
        """
        count = db.query(PromptTemplate).count()
        if count > 0:
            logger.info(
                "seed_defaults : table non vide (%d templates), seed ignoré.", count
            )
            return

        logger.info("seed_defaults : insertion des %d templates par défaut…", len(_DEFAULT_TEMPLATES))
        for entry in _DEFAULT_TEMPLATES:
            template = PromptTemplate(**entry)
            db.add(template)

        db.commit()
        logger.info("seed_defaults : terminé.")


# Instance singleton utilisable par injection de dépendances FastAPI
prompt_template_service = PromptTemplateService()
