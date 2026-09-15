"""Publication sociale du Pipeline V2.

Ce service est le point d'entrée unique de publication pour les flux Excel et
Google Sheets. Il sépare strictement la simulation de la publication réelle et
réutilise les mêmes publishers OAuth que le mode manuel.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.pipeline import PipelineRow
from app.models.social_oauth import SocialPost
from app.models.video_version import VideoVersion
from app.services.social_publishing import social_publishing_manager
from app.services.social_simulation import social_simulation_service


@dataclass(frozen=True)
class PipelinePublicationResult:
    """Résultat normalisé d'une publication Pipeline V2."""

    provider: str
    mode: str
    external_call: bool
    status: str
    post_id: Optional[str] = None
    post_url: Optional[str] = None
    social_post: Optional[SocialPost] = None


class PipelinePublicationService:
    """Publie une ligne Pipeline V2 en simulation ou via une API réelle."""

    SUPPORTED_PLATFORMS = {"tiktok", "linkedin", "youtube", "facebook"}
    REAL_MODE = "REAL_ALLOWED"
    SIMULATION_MODE = "SIMULATION"

    @classmethod
    def normalize_platform(cls, value: str) -> str:
        """Normalise une plateforme et refuse les valeurs inconnues."""
        normalized = (value or "").strip().lower()
        if normalized not in cls.SUPPORTED_PLATFORMS:
            raise ValueError(
                f"Plateforme non supportée pour le Pipeline V2 : {value!r}"
            )
        return normalized

    @classmethod
    def normalize_mode(cls, value: Optional[str]) -> str:
        """Retourne un mode sûr, avec simulation par défaut."""
        normalized = (value or cls.SIMULATION_MODE).strip().upper()
        if normalized not in {cls.SIMULATION_MODE, cls.REAL_MODE}:
            raise ValueError(f"Mode de publication inconnu : {value!r}")
        return normalized

    @staticmethod
    def _existing_post(
        db: Session,
        video_version_id: int,
        provider: str,
        statuses: tuple[str, ...],
    ) -> Optional[SocialPost]:
        return (
            db.query(SocialPost)
            .filter(
                SocialPost.video_version_id == video_version_id,
                SocialPost.provider_name == provider,
                SocialPost.status.in_(statuses),
            )
            .order_by(SocialPost.created_at.desc())
            .first()
        )

    async def publish_pipeline_row(
        self,
        *,
        pipeline_row: PipelineRow,
        video_version: VideoVersion,
        db: Session,
        publication_mode: Optional[str],
        real_publication_confirmed: bool,
    ) -> PipelinePublicationResult:
        """Publie une ligne, sans jamais contourner les garde-fous de sécurité."""
        provider = self.normalize_platform(pipeline_row.plateforme_cible)
        mode = self.normalize_mode(publication_mode)

        if not video_version or not video_version.video_url:
            raise ValueError("La vidéo générée est indisponible pour la publication")

        if mode == self.REAL_MODE and not real_publication_confirmed:
            raise ValueError(
                "Confirmation obligatoire avant toute publication réelle automatique"
            )

        # Une publication réussie ou en cours est la source de vérité. Une ligne
        # déjà publiée ne doit jamais déclencher un second appel à Facebook.
        existing = self._existing_post(
            db,
            video_version.id,
            provider,
            ("published", "processing", "simulated"),
        )
        if existing:
            # Un enregistrement déjà présent est la source de vérité. Cette
            # invocation ne fait donc aucun appel externe, y compris si le
            # réglage courant est passé de SIMULATION à REAL_ALLOWED.
            return PipelinePublicationResult(
                provider=provider,
                mode=mode,
                external_call=False,
                status=existing.status,
                post_id=existing.post_id,
                post_url=existing.post_url,
                social_post=existing,
            )

        post_data: dict[str, Any] = {
            "title": pipeline_row.id_video or "Vidéo générée par CamerFlow",
            "description": pipeline_row.caption or pipeline_row.script or "",
            "privacy_level": "PUBLIC_TO_EVERYONE",
            "scheduled_at": None,
        }

        if mode == self.SIMULATION_MODE:
            posts = await social_simulation_service.simulate(
                user_id=str(pipeline_row.user_id),
                video_version=video_version,
                platforms=[provider],
                post_data=post_data,
                db=db,
            )
            post = posts[0]
            return PipelinePublicationResult(
                provider=provider,
                mode=mode,
                external_call=False,
                status=post.status,
                post_id=post.post_id,
                post_url=post.post_url,
                social_post=post,
            )

        # Le manager réel résout la connexion OAuth, déchiffre/renouvelle le
        # token et appelle FacebookPublisher pour la plateforme facebook.
        posts = await social_publishing_manager.publish_to_platforms(
            user_id=str(pipeline_row.user_id),
            video_version_id=str(video_version.uuid or video_version.id),
            platforms=[provider],
            post_data=post_data,
            db=db,
        )
        post = next((item for item in posts if item.status == "published"), None)
        if post is None:
            failed = posts[0] if posts else None
            raise ValueError(
                (failed.error_message if failed else None)
                or f"Publication {provider} non confirmée par le provider"
            )

        return PipelinePublicationResult(
            provider=provider,
            mode=mode,
            external_call=True,
            status=post.status,
            post_id=post.post_id,
            post_url=post.post_url,
            social_post=post,
        )


pipeline_publication_service = PipelinePublicationService()
