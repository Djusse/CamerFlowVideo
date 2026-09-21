"""Publication sociale du Pipeline V2.

Ce service est le point d'entrée unique de publication pour les flux Excel et
Google Sheets. Il sépare strictement la simulation de la publication réelle et
réutilise les mêmes publishers OAuth que le mode manuel.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.pipeline import PipelineRow
from app.models.social_oauth import SocialPost
from app.models.video_version import VideoVersion
from app.models.zernio import ZernioLinkedInConnection, ZernioTikTokConnection
from app.services.social_publishing import social_publishing_manager
from app.services.social_simulation import social_simulation_service
from app.services.storage_service import PublicVideoURLUnavailable, storage_service
from app.services.video_validation import (
    TikTokVideoValidationError,
    validate_tiktok_video_fps,
)
from app.services.zernio_client import (
    ZernioAPIError,
    ZernioConfigurationError,
    zernio_client,
)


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

    # Le verrou évite deux réservations simultanées dans un même worker FastAPI.
    # La réservation commitée en base reste la source de vérité pour les appels
    # suivants et après un rechargement de page.
    _tiktok_reservation_lock = asyncio.Lock()
    _linkedin_reservation_lock = asyncio.Lock()

    SUPPORTED_PLATFORMS = {"tiktok", "linkedin", "youtube", "facebook"}
    ZERNIO_TIKTOK_PROVIDER = "tiktok_zernio"
    ZERNIO_LINKEDIN_PROVIDER = "linkedin_zernio"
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

    @classmethod
    def _provider_name(cls, platform: str) -> str:
        """Retourne le fournisseur technique utilisé par le Pipeline V2."""
        if platform == "tiktok":
            return cls.ZERNIO_TIKTOK_PROVIDER
        if platform == "linkedin":
            return cls.ZERNIO_LINKEDIN_PROVIDER
        return platform

    # YouTube et Facebook reposent sur un vocabulaire de visibilité différent de
    # TikTok : « PUBLIC_TO_EVERYONE » y est inconnu et provoque un repli sur la
    # valeur par défaut. La traduction est donc centralisée par plateforme.
    PRIVACY_LEVEL_BY_PLATFORM = {
        "tiktok": "PUBLIC_TO_EVERYONE",
        "youtube": "public",
        "facebook": "PUBLIC_TO_EVERYONE",
        "linkedin": "PUBLIC_TO_EVERYONE",
    }

    @classmethod
    def _privacy_level_for(cls, platform: str) -> str:
        """Retourne la visibilité attendue par le provider cible.

        Le Pipeline V2 n'expose pas de choix de visibilité : la valeur par défaut
        est publique, avec un repli explicite sur TikTok pour les plateformes non
        répertoriées.
        """
        return cls.PRIVACY_LEVEL_BY_PLATFORM.get(platform, "PUBLIC_TO_EVERYONE")

    # YouTube tronque les titres au-delà de 100 caractères.
    MAX_POST_TITLE_LENGTH = 100

    @classmethod
    def _post_title(cls, pipeline_row: PipelineRow) -> str:
        """Titre lisible de la publication, déduit du contenu de la ligne.

        ``id_video`` n'est qu'un libellé technique que plusieurs lignes peuvent
        partager : il ne sert donc que de dernier repli. Le snapshot Excel porte
        les informations éditoriales saisies par l'utilisateur.
        """
        snapshot = getattr(pipeline_row, "excel_snapshot", None)
        if isinstance(snapshot, dict):
            for key in ("nom_produit", "benefice_principal"):
                value = str(snapshot.get(key) or "").strip()
                if value:
                    return value[: cls.MAX_POST_TITLE_LENGTH]

        fallback = (pipeline_row.id_video or "").strip()
        return (fallback or "Vidéo générée par CamerFlow")[: cls.MAX_POST_TITLE_LENGTH]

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
        platform = self.normalize_platform(pipeline_row.plateforme_cible)
        provider = self._provider_name(platform)
        mode = self.normalize_mode(publication_mode)

        if not video_version or not video_version.video_url:
            raise ValueError("La vidéo générée est indisponible pour la publication")

        if mode == self.REAL_MODE and not real_publication_confirmed:
            raise ValueError(
                "Confirmation obligatoire avant toute publication réelle automatique"
            )

        # Une publication réussie ou en cours est la source de vérité. Une ligne
        # déjà publiée ne doit jamais déclencher un second appel à Facebook.
        #
        # Un enregistrement purement ``simulated`` (aucun appel externe) ne doit
        # toutefois pas bloquer une publication réellement demandée : la
        # génération vidéo du workflow manuel trace une simulation pour rester
        # idempotente, et l'activation ultérieure du mode réel doit encore
        # pouvoir publier.
        reuse_statuses = (
            ("published", "processing")
            if mode == self.REAL_MODE
            else ("published", "processing", "simulated")
        )
        existing = self._existing_post(
            db,
            video_version.id,
            provider,
            reuse_statuses,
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
            "title": self._post_title(pipeline_row),
            "description": pipeline_row.caption or pipeline_row.script or "",
            "privacy_level": self._privacy_level_for(platform),
            "scheduled_at": None,
        }

        if mode == self.SIMULATION_MODE:
            if platform in {"tiktok", "linkedin"}:
                post = self._simulate_zernio_post(
                    pipeline_row=pipeline_row,
                    video_version=video_version,
                    post_data=post_data,
                    db=db,
                    provider=provider,
                )
                return PipelinePublicationResult(
                    provider=provider,
                    mode=mode,
                    external_call=False,
                    status=post.status,
                    post_id=post.post_id,
                    post_url=post.post_url,
                    social_post=post,
                )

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

        if platform == "tiktok":
            return await self._publish_zernio_tiktok(
                pipeline_row=pipeline_row,
                video_version=video_version,
                post_data=post_data,
                db=db,
                provider=provider,
            )
        if platform == "linkedin":
            return await self.publish_linkedin_video(
                user_id=str(pipeline_row.user_id),
                video_version=video_version,
                post_data=post_data,
                db=db,
            )

        # Le manager direct est conservé pour Facebook et YouTube.
        posts = await social_publishing_manager.publish_to_platforms(
            user_id=str(pipeline_row.user_id),
            video_version_id=str(video_version.uuid or video_version.id),
            platforms=[platform],
            post_data=post_data,
            db=db,
        )
        post = next((item for item in posts if item.status == "published"), None)
        if post is None:
            failed = posts[0] if posts else None
            raise ValueError(
                (failed.error_message if failed else None)
                or f"Publication {platform} non confirmée par le provider"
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

    async def publish_linkedin_message(
        self,
        *,
        pipeline_row: PipelineRow,
        message: str,
        db: Session,
        publication_mode: Optional[str],
        real_publication_confirmed: bool,
    ) -> PipelinePublicationResult:
        """Publie un message LinkedIn (sans vidéo) en respectant le mode du lot.

        Les messages n'ont pas de ``VideoVersion`` : la trace reste dans le
        journal de la ligne Pipeline. Les garde-fous sont identiques à ceux des
        vidéos — aucun appel externe hors ``REAL_ALLOWED`` confirmé.
        """
        mode = self.normalize_mode(publication_mode)
        text = (message or "").strip()
        if not text:
            raise ValueError("Le message LinkedIn à publier est vide")

        provider = self.ZERNIO_LINKEDIN_PROVIDER
        if mode == self.SIMULATION_MODE:
            return PipelinePublicationResult(
                provider=provider,
                mode=mode,
                external_call=False,
                status="simulated",
                post_id=f"simulation-linkedin-zernio-{pipeline_row.id}",
                post_url=None,
            )

        if not real_publication_confirmed:
            raise ValueError(
                "Confirmation obligatoire avant toute publication réelle automatique"
            )

        connection = self._get_linkedin_connection(db, str(pipeline_row.user_id))
        existing = (
            db.query(SocialPost)
            .filter(
                SocialPost.user_id == str(pipeline_row.user_id),
                SocialPost.project_id == pipeline_row.project_id,
                SocialPost.provider_name == provider,
                SocialPost.status.in_(("processing", "published")),
            )
            .order_by(SocialPost.created_at.desc())
            .first()
        )
        if existing:
            return PipelinePublicationResult(
                provider=provider,
                mode=mode,
                external_call=False,
                status=existing.status,
                post_id=existing.post_id,
                post_url=existing.post_url,
                social_post=existing,
            )

        post = SocialPost(
            user_id=str(pipeline_row.user_id),
            video_version_id=None,
            project_id=pipeline_row.project_id,
            provider_name=provider,
            status="processing",
            title=self._post_title(pipeline_row),
            description=text,
            privacy_level="PUBLIC_TO_EVERYONE",
            created_at=datetime.now(timezone.utc),
        )
        db.add(post)
        db.commit()
        db.refresh(post)

        try:
            await zernio_client.dry_run_linkedin_post(
                account_id=connection.account_id,
                organization_urn=connection.organization_urn,
                content=text,
            )
            result = await zernio_client.create_linkedin_post(
                account_id=connection.account_id,
                organization_urn=connection.organization_urn,
                content=text,
            )
        except (ZernioAPIError, ZernioConfigurationError, ValueError) as exc:
            post.status = "failed"
            post.error_message = str(exc)
            connection.last_error = str(exc)
            db.commit()
            raise ValueError(str(exc)) from exc

        post.status = (
            "published"
            if result.status in {"published", "completed", "success"}
            else "processing"
        )
        post.post_id = result.post_id
        post.post_url = result.post_url
        post.published_at = (
            datetime.now(timezone.utc) if post.status == "published" else None
        )
        post.error_message = None
        connection.last_error = None
        db.commit()
        db.refresh(post)

        return PipelinePublicationResult(
            provider=provider,
            mode=mode,
            external_call=True,
            status=post.status,
            post_id=result.post_id,
            post_url=result.post_url,
            social_post=post,
        )

    @staticmethod
    def _simulate_zernio_post(
        *,
        pipeline_row: PipelineRow,
        video_version: VideoVersion,
        post_data: dict[str, Any],
        db: Session,
        provider: str,
    ) -> SocialPost:
        """Trace locale Zernio sans lire la configuration ni appeler HTTP."""
        import uuid

        post = SocialPost(
            user_id=str(pipeline_row.user_id),
            video_version_id=video_version.id,
            project_id=video_version.project_id,
            provider_name=provider,
            post_id=f"simulation-{provider}-{video_version.id}-{uuid.uuid4().hex}",
            post_url=None,
            status="simulated",
            title=post_data.get("title", ""),
            description=post_data.get("description", ""),
            privacy_level="PUBLIC_TO_EVERYONE",
            scheduled_at=None,
            published_at=None,
            error_message="Simulation locale Zernio : aucun appel externe effectué.",
            created_at=datetime.now(timezone.utc),
        )
        db.add(post)
        db.commit()
        db.refresh(post)
        return post

    @staticmethod
    def _scheduled_at_naive_utc(value: Any) -> Optional[datetime]:
        """Normalise une date planifiée pour la colonne UTC naïve historique."""
        if value is None:
            return None
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    @staticmethod
    def _get_linkedin_connection(
        db: Session,
        user_id: str,
    ) -> ZernioLinkedInConnection:
        connection = (
            db.query(ZernioLinkedInConnection)
            .filter(
                ZernioLinkedInConnection.user_id == str(user_id),
                ZernioLinkedInConnection.connection_status == "CONNECTED",
            )
            .order_by(ZernioLinkedInConnection.updated_at.desc())
            .first()
        )
        if (
            connection is None
            or not connection.account_id
            or not connection.organization_urn
        ):
            raise ValueError(
                "Aucune page LinkedIn entreprise Zernio active. "
                "Rattachez le compte et choisissez une organisation dans /social."
            )
        return connection

    def schedule_linkedin_video(
        self,
        *,
        user_id: str,
        video_version: VideoVersion,
        post_data: dict[str, Any],
        scheduled_at: datetime,
        db: Session,
    ) -> SocialPost:
        self._get_linkedin_connection(db, user_id)
        post = SocialPost(
            user_id=str(user_id),
            video_version_id=video_version.id,
            project_id=video_version.project_id,
            provider_name=self.ZERNIO_LINKEDIN_PROVIDER,
            status="pending",
            title=post_data.get("title", ""),
            description=post_data.get("description", ""),
            privacy_level="PUBLIC_TO_EVERYONE",
            scheduled_at=self._scheduled_at_naive_utc(scheduled_at),
            created_at=datetime.now(timezone.utc),
        )
        db.add(post)
        db.commit()
        db.refresh(post)
        return post

    async def publish_linkedin_video(
        self,
        *,
        user_id: str,
        video_version: VideoVersion,
        post_data: dict[str, Any],
        db: Session,
        existing_post: Optional[SocialPost] = None,
    ) -> PipelinePublicationResult:
        """Publie une vidéo sur une page entreprise LinkedIn via Zernio."""
        provider = self.ZERNIO_LINKEDIN_PROVIDER
        connection = self._get_linkedin_connection(db, user_id)

        async with self._linkedin_reservation_lock:
            post = existing_post
            if post is None:
                post = (
                    db.query(SocialPost)
                    .filter(
                        SocialPost.user_id == str(user_id),
                        SocialPost.video_version_id == video_version.id,
                        SocialPost.provider_name == provider,
                        SocialPost.status.in_(("pending", "processing", "published")),
                    )
                    .order_by(SocialPost.created_at.desc())
                    .first()
                )
            if post is not None and post.status in {
                "processing",
                "published",
            }:
                return PipelinePublicationResult(
                    provider=provider,
                    mode=self.REAL_MODE,
                    external_call=False,
                    status=post.status,
                    post_id=post.post_id,
                    post_url=post.post_url,
                    social_post=post,
                )
            if post is None:
                post = SocialPost(
                    user_id=str(user_id),
                    video_version_id=video_version.id,
                    project_id=video_version.project_id,
                    provider_name=provider,
                    status="processing",
                    title=post_data.get("title", ""),
                    description=post_data.get("description", ""),
                    privacy_level="PUBLIC_TO_EVERYONE",
                    created_at=datetime.now(timezone.utc),
                )
                db.add(post)
                db.commit()
                db.refresh(post)
            else:
                # Migre à la volée une ancienne planification LinkedIn directe.
                post.provider_name = provider
                post.status = "processing"
                post.error_message = None
                db.commit()

        try:
            try:
                public_video_url = await storage_service.get_verified_public_video_url(
                    video_version.video_url or ""
                )
            except PublicVideoURLUnavailable as exc:
                raise ValueError(
                    "Publication LinkedIn Zernio bloquée : la vidéo doit être "
                    f"accessible via une URL HTTPS publique ({exc})"
                ) from exc
            await zernio_client.dry_run_linkedin_post(
                account_id=connection.account_id,
                organization_urn=connection.organization_urn,
                content=post_data.get("description", ""),
                video_url=public_video_url,
            )
            result = await zernio_client.create_linkedin_post(
                account_id=connection.account_id,
                organization_urn=connection.organization_urn,
                content=post_data.get("description", ""),
                video_url=public_video_url,
            )
        except (ZernioAPIError, ZernioConfigurationError, ValueError) as exc:
            post.status = "failed"
            post.error_message = str(exc)
            connection.last_error = str(exc)
            db.commit()
            raise ValueError(str(exc)) from exc

        post.status = (
            "published"
            if result.status in {"published", "completed", "success"}
            else "processing"
        )
        post.post_id = result.post_id
        post.post_url = result.post_url
        post.published_at = (
            datetime.now(timezone.utc) if post.status == "published" else None
        )
        post.error_message = None
        connection.last_error = None
        db.commit()
        db.refresh(post)
        return PipelinePublicationResult(
            provider=provider,
            mode=self.REAL_MODE,
            external_call=True,
            status=post.status,
            post_id=post.post_id,
            post_url=post.post_url,
            social_post=post,
        )

    def schedule_tiktok_video(
        self,
        *,
        user_id: str,
        video_version: VideoVersion,
        post_data: dict[str, Any],
        scheduled_at: datetime,
        db: Session,
    ) -> SocialPost:
        """Crée une publication TikTok Zernio en attente, sans appel externe."""
        connection = (
            db.query(ZernioTikTokConnection)
            .filter(
                ZernioTikTokConnection.user_id == str(user_id),
                ZernioTikTokConnection.connection_status == "CONNECTED",
            )
            .order_by(ZernioTikTokConnection.updated_at.desc())
            .first()
        )
        if connection is None or not connection.account_id:
            raise ValueError(
                "Aucune connexion TikTok Zernio active avec account_id. "
                "Terminez le parcours de connexion étape par étape."
            )

        post = SocialPost(
            user_id=str(user_id),
            video_version_id=video_version.id,
            project_id=video_version.project_id,
            provider_name=self.ZERNIO_TIKTOK_PROVIDER,
            status="pending",
            title=post_data.get("title", ""),
            description=post_data.get("description", ""),
            privacy_level="PUBLIC_TO_EVERYONE",
            scheduled_at=self._scheduled_at_naive_utc(scheduled_at),
            published_at=None,
            error_message=None,
            created_at=datetime.now(timezone.utc),
        )
        db.add(post)
        db.commit()
        db.refresh(post)
        return post

    async def publish_tiktok_video(
        self,
        *,
        user_id: str,
        video_version: VideoVersion,
        post_data: dict[str, Any],
        db: Session,
        existing_post: Optional[SocialPost] = None,
    ) -> PipelinePublicationResult:
        """Publie une vidéo TikTok réelle exclusivement via Zernio.

        Une réservation locale est créée avant tout appel à Zernio. Cela rend la
        publication idempotente : un second clic, un double envoi réseau ou une
        relance de page réutilise le post existant au lieu de créer un deuxième
        ``POST /posts`` que Zernio refuserait ensuite en HTTP 409.
        """
        provider = self.ZERNIO_TIKTOK_PROVIDER
        connection = (
            db.query(ZernioTikTokConnection)
            .filter(
                ZernioTikTokConnection.user_id == str(user_id),
                ZernioTikTokConnection.connection_status == "CONNECTED",
            )
            .order_by(ZernioTikTokConnection.updated_at.desc())
            .first()
        )
        if connection is None or not connection.account_id:
            raise ValueError(
                "Aucune connexion TikTok Zernio active avec account_id. "
                "Terminez le parcours de connexion étape par étape."
            )

        # Le verrou protège la séquence « recherche puis réservation » dans un
        # même processus FastAPI. La réservation commitée protège ensuite les
        # appels suivants, même si le premier est encore traité par Zernio.
        async with self._tiktok_reservation_lock:
            post = existing_post
            if post is None:
                candidate = (
                    db.query(SocialPost)
                    .filter(
                        SocialPost.user_id == str(user_id),
                        SocialPost.video_version_id == video_version.id,
                        SocialPost.provider_name == provider,
                        SocialPost.status.in_(("pending", "processing", "published")),
                    )
                    .order_by(SocialPost.created_at.desc())
                    .first()
                )
                if (
                    candidate is not None
                    and getattr(candidate, "provider_name", None) == provider
                    and getattr(candidate, "status", None)
                    in {"pending", "processing", "published"}
                ):
                    post = candidate

            if post is not None:
                return PipelinePublicationResult(
                    provider=provider,
                    mode=self.REAL_MODE,
                    external_call=False,
                    status=post.status,
                    post_id=post.post_id,
                    post_url=post.post_url,
                    social_post=post,
                )

            post = SocialPost(
                user_id=str(user_id),
                video_version_id=video_version.id,
                project_id=video_version.project_id,
                provider_name=provider,
                status="processing",
                title=post_data.get("title", ""),
                description=post_data.get("description", ""),
                privacy_level="PUBLIC_TO_EVERYONE",
                scheduled_at=None,
                published_at=None,
                error_message=None,
                created_at=datetime.now(timezone.utc),
            )
            db.add(post)
            db.commit()
            db.refresh(post)

        try:
            try:
                public_video_url = await storage_service.get_verified_public_video_url(
                    video_version.video_url or "",
                )
                validate_tiktok_video_fps(
                    video_version.video_url or "",
                    storage_service,
                )
            except PublicVideoURLUnavailable as exc:
                raise ValueError(
                    "Publication TikTok Zernio bloquée : la vidéo doit être exposée "
                    f"via une URL HTTPS publique directement téléchargeable ({exc})"
                ) from exc

            creator_info = await zernio_client.get_tiktok_creator_info(
                account_id=connection.account_id,
            )
            zernio_client.validate_public_tiktok_capabilities(creator_info)
            connection.creator_info = creator_info
            connection.creator_info_synced_at = datetime.utcnow()
            connection.last_error = None
            db.commit()

            # Le dryRun est obligatoire avant chaque nouvelle publication réelle.
            await zernio_client.dry_run_post(
                account_id=connection.account_id,
                video_url=public_video_url,
                caption=post_data.get("description", ""),
                title=post_data.get("title"),
                is_aigc=post_data.get("is_aigc", True),
            )
            zernio_result = await zernio_client.create_tiktok_post(
                account_id=connection.account_id,
                video_url=public_video_url,
                caption=post_data.get("description", ""),
                title=post_data.get("title"),
                is_aigc=post_data.get("is_aigc", True),
            )
        except (TikTokVideoValidationError, ZernioAPIError, ZernioConfigurationError, ValueError) as exc:
            post.status = "failed"
            post.error_message = str(exc)
            db.commit()
            if isinstance(exc, (ZernioAPIError, ZernioConfigurationError)):
                connection.last_error = str(exc)
                db.commit()
            raise ValueError(str(exc)) from exc

        status = zernio_result.status or "processing"
        post.status = "published" if status == "published" else "processing"
        post.post_id = zernio_result.post_id
        post.post_url = zernio_result.post_url
        post.title = post_data.get("title", "")
        post.description = post_data.get("description", "")
        post.privacy_level = "PUBLIC_TO_EVERYONE"
        post.scheduled_at = None
        post.published_at = datetime.now(timezone.utc) if post.status == "published" else None
        post.error_message = None
        db.commit()
        db.refresh(post)
        return PipelinePublicationResult(
            provider=provider,
            mode=self.REAL_MODE,
            external_call=True,
            status=post.status,
            post_id=post.post_id,
            post_url=post.post_url,
            social_post=post,
        )

    async def _publish_zernio_tiktok(
        self,
        *,
        pipeline_row: PipelineRow,
        video_version: VideoVersion,
        post_data: dict[str, Any],
        db: Session,
        provider: str,
    ) -> PipelinePublicationResult:
        """Publie TikTok via le point d'entrée Zernio partagé."""
        return await self.publish_tiktok_video(
            user_id=str(pipeline_row.user_id),
            video_version=video_version,
            post_data=post_data,
            db=db,
        )


pipeline_publication_service = PipelinePublicationService()
