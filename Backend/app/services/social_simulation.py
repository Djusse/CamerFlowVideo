"""Simulation sûre des publications sociales.

Ce service ne possède aucune dépendance vers les publishers réels et ne lit
jamais les tokens OAuth. Il produit uniquement des enregistrements locaux
marqués ``simulated``.
"""

from datetime import datetime, timezone
import uuid
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.social_oauth import SocialPost
from app.models.video_version import VideoVersion


class SocialSimulationService:
    """Valide et trace une publication sans contacter une API externe."""

    SUPPORTED_PLATFORMS = {"tiktok", "linkedin", "youtube", "facebook"}

    async def simulate(
        self,
        user_id: str,
        video_version: VideoVersion,
        platforms: List[str],
        post_data: Dict[str, Any],
        db: Session,
    ) -> List[SocialPost]:
        normalized = [platform.lower() for platform in platforms]
        unsupported = sorted(set(normalized) - self.SUPPORTED_PLATFORMS)
        if unsupported:
            raise ValueError(f"Plateforme(s) non supportée(s): {', '.join(unsupported)}")
        if not normalized:
            raise ValueError("Sélectionnez au moins une plateforme")

        now = datetime.now(timezone.utc)
        scheduled_at = post_data.get("scheduled_at")
        posts: List[SocialPost] = []
        for platform in normalized:
            post = SocialPost(
                user_id=user_id,
                video_version_id=video_version.id,
                project_id=video_version.project_id,
                provider_name=platform,
                post_id=f"simulation-{platform}-{video_version.id}-{uuid.uuid4().hex}",
                post_url=None,
                status="simulated",
                title=post_data.get("title", ""),
                description=post_data.get("description", ""),
                privacy_level=post_data.get("privacy_level", "PUBLIC_TO_EVERYONE"),
                scheduled_at=scheduled_at,
                published_at=None,
                error_message="Simulation locale : aucun appel externe effectué.",
                created_at=now,
            )
            db.add(post)
            posts.append(post)

        db.commit()
        for post in posts:
            db.refresh(post)
        return posts


social_simulation_service = SocialSimulationService()
