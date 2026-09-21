"""Tests de sécurité et d'idempotence de la publication Pipeline V2."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.services.pipeline_publication_service import PipelinePublicationService


class FakeQuery:
    """Requête factice qui honore réellement le filtre ``status.in_(...)``.

    Sans cela, la même ligne serait retournée quel que soit le statut demandé et
    le test ne pourrait pas distinguer une publication déjà effectuée d'un simple
    vestige de simulation : c'est précisément le comportement que
    ``_existing_post`` exploite pour son idempotence.
    """

    def __init__(self, value=None):
        self.value = value
        self._statuses = None

    def filter(self, *args, **kwargs):
        for criterion in args:
            if getattr(criterion, "operator", None) is not None and (
                getattr(criterion.operator, "__name__", "") == "in_op"
            ):
                left = getattr(criterion, "left", None)
                if getattr(left, "key", None) == "status":
                    self._statuses = tuple(criterion.right.value)
        return self

    def order_by(self, *args, **kwargs):
        return self

    def first(self):
        if self.value is None:
            return None
        # Certains tests réutilisent la même valeur factice pour des modèles très
        # différents (connexion Zernio sans colonne ``status``). Le filtre n'est
        # donc appliqué que si la valeur porte réellement un statut.
        if self._statuses is not None and hasattr(self.value, "status"):
            if self.value.status not in self._statuses:
                return None
        return self.value


class FakeDb:
    def __init__(self, existing=None, existing_post=None):
        self.existing = existing
        self.existing_post = existing_post
        self.added = []
        self.commit_count = 0

    def query(self, model):
        from app.models.social_oauth import SocialPost

        if self.existing_post is not None and model is SocialPost:
            return FakeQuery(self.existing_post)
        return FakeQuery(self.existing)

    def add(self, item):
        self.added.append(item)

    def commit(self):
        self.commit_count += 1

    def refresh(self, _item):
        return None


def make_row(platform="facebook"):
    return SimpleNamespace(
        id="row-1",
        user_id="user-1",
        project_id="project-1",
        id_video="video-1",
        plateforme_cible=platform,
        caption="Une légende de test",
        script="Un script de test",
    )


def make_video():
    return SimpleNamespace(
        id=42,
        uuid="video-uuid-42",
        project_id="project-1",
        video_url="internal://video-42.mp4",
    )


def test_simulation_pipeline_ne_contacte_pas_le_manager_reel():
    async def run_test():
        db = FakeDb()
        service = PipelinePublicationService()
        real_manager = AsyncMock()

        with patch(
            "app.services.pipeline_publication_service.social_publishing_manager",
            real_manager,
        ):
            result = await service.publish_pipeline_row(
                pipeline_row=make_row(),
                video_version=make_video(),
                db=db,
                publication_mode="SIMULATION",
                real_publication_confirmed=False,
            )

        assert result.mode == "SIMULATION"
        assert result.external_call is False
        assert result.status == "simulated"
        assert result.post_url is None
        real_manager.publish_to_platforms.assert_not_awaited()
        assert len(db.added) == 1
        assert db.added[0].provider_name == "facebook"

    import asyncio

    asyncio.run(run_test())


def test_mode_reel_sans_confirmation_est_refuse():
    async def run_test():
        service = PipelinePublicationService()
        db = FakeDb()

        with pytest.raises(ValueError, match="Confirmation obligatoire"):
            await service.publish_pipeline_row(
                pipeline_row=make_row(),
                video_version=make_video(),
                db=db,
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=False,
            )

        assert db.added == []

    import asyncio

    asyncio.run(run_test())


def test_mode_reel_confirme_utilise_le_manager_facebook():
    async def run_test():
        db = FakeDb()
        service = PipelinePublicationService()
        published_post = SimpleNamespace(
            status="published",
            post_id="facebook-post-1",
            post_url="https://facebook.example/posts/1",
            error_message=None,
        )
        real_manager = AsyncMock(
            publish_to_platforms=AsyncMock(return_value=[published_post])
        )

        with patch(
            "app.services.pipeline_publication_service.social_publishing_manager",
            real_manager,
        ):
            result = await service.publish_pipeline_row(
                pipeline_row=make_row(),
                video_version=make_video(),
                db=db,
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )

        assert result.external_call is True
        assert result.status == "published"
        assert result.post_id == "facebook-post-1"
        real_manager.publish_to_platforms.assert_awaited_once_with(
            user_id="user-1",
            video_version_id="video-uuid-42",
            platforms=["facebook"],
            post_data={
                "title": "video-1",
                "description": "Une légende de test",
                "privacy_level": "PUBLIC_TO_EVERYONE",
                "scheduled_at": None,
            },
            db=db,
        )

    import asyncio

    asyncio.run(run_test())


def test_plateforme_inconnue_est_rejetee_sans_fallback():
    async def run_test():
        service = PipelinePublicationService()
        with pytest.raises(ValueError, match="Plateforme non supportée"):
            await service.publish_pipeline_row(
                pipeline_row=make_row(platform="mastodon"),
                video_version=make_video(),
                db=FakeDb(),
                publication_mode="SIMULATION",
                real_publication_confirmed=False,
            )

    import asyncio

    asyncio.run(run_test())


def test_publication_simulee_existante_est_idempotente_en_simulation():
    """En simulation, un post déjà simulé reste réutilisé sans nouvel appel."""
    async def run_test():
        existing = SimpleNamespace(
            status="simulated",
            post_id="simulation-facebook-existing",
            post_url=None,
        )
        db = FakeDb(existing=existing)
        service = PipelinePublicationService()
        real_manager = AsyncMock()

        with patch(
            "app.services.pipeline_publication_service.social_publishing_manager",
            real_manager,
        ):
            result = await service.publish_pipeline_row(
                pipeline_row=make_row(),
                video_version=make_video(),
                db=db,
                publication_mode="SIMULATION",
                real_publication_confirmed=False,
            )

        assert result.status == "simulated"
        assert result.external_call is False
        assert result.social_post is existing
        real_manager.publish_to_platforms.assert_not_awaited()
        assert db.added == []

    import asyncio

    asyncio.run(run_test())


def test_publication_reelle_ignore_la_simulation_precedente_de_generation():
    """Une simulation de génération ne bloque pas une publication réellement demandée.

    L'étape « Génération vidéo » trace une simulation locale pour rester
    idempotente. Si l'utilisateur active ensuite le mode réel, ce vestige ne doit
    pas être pris pour une publication déjà effectuée, sinon TikTok ne serait
    jamais alimenté.
    """
    async def run_test():
        existing = SimpleNamespace(
            status="simulated",
            post_id="simulation-facebook-existing",
            post_url=None,
        )
        db = FakeDb(existing=existing)
        service = PipelinePublicationService()
        real_manager = AsyncMock()
        published = SimpleNamespace(
            status="published",
            post_id="facebook-real-42",
            post_url="https://facebook.com/real-42",
            error_message=None,
        )
        real_manager.publish_to_platforms = AsyncMock(return_value=[published])

        with patch(
            "app.services.pipeline_publication_service.social_publishing_manager",
            real_manager,
        ):
            result = await service.publish_pipeline_row(
                pipeline_row=make_row(),
                video_version=make_video(),
                db=db,
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )

        assert result.external_call is True
        assert result.status == "published"
        assert result.post_id == "facebook-real-42"
        real_manager.publish_to_platforms.assert_awaited_once()

    import asyncio

    asyncio.run(run_test())


def test_publication_tiktok_reelle_passe_par_zernio_avec_titre_legende_et_processing():
    async def run_test():
        import asyncio
        from app.services.zernio_client import ZernioPostResult

        connection = SimpleNamespace(
            account_id="zernio-account-42",
            creator_info=None,
            creator_info_synced_at=None,
            last_error="ancienne erreur",
        )
        db = FakeDb(existing=connection)
        video = make_video()
        service = PipelinePublicationService()
        call_order = []

        async def creator_info(**kwargs):
            call_order.append("creator-info")
            assert kwargs == {"account_id": "zernio-account-42"}
            return {"privacy_level_options": [{"value": "PUBLIC_TO_EVERYONE"}]}

        async def dry_run(**kwargs):
            call_order.append("dryRun")
            assert kwargs["account_id"] == "zernio-account-42"
            assert kwargs["video_url"] == "https://cdn.example/video-42.mp4"
            assert kwargs["caption"] == "Légende #camerflow #tiktok"
            assert kwargs["title"] == "Titre TikTok"
            return {"valid": True}

        async def create_post(**kwargs):
            call_order.append("create")
            assert kwargs["account_id"] == "zernio-account-42"
            assert kwargs["video_url"] == "https://cdn.example/video-42.mp4"
            assert kwargs["caption"] == "Légende #camerflow #tiktok"
            assert kwargs["title"] == "Titre TikTok"
            return ZernioPostResult(
                post_id="zernio-post-42",
                status="processing",
                post_url=None,
                raw={"status": "processing"},
            )

        with patch(
            "app.services.pipeline_publication_service.storage_service.get_verified_public_video_url",
            new=AsyncMock(return_value="https://cdn.example/video-42.mp4"),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.get_tiktok_creator_info",
            new=AsyncMock(side_effect=creator_info),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.dry_run_post",
            new=AsyncMock(side_effect=dry_run),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.create_tiktok_post",
            new=AsyncMock(side_effect=create_post),
        ), patch(
            "app.services.pipeline_publication_service.social_publishing_manager.publish_to_platforms",
            new=AsyncMock(side_effect=AssertionError("OAuth historique TikTok utilisé")),
        ):
            result = await service.publish_tiktok_video(
                user_id="user-1",
                video_version=video,
                post_data={
                    "title": "Titre TikTok",
                    "description": "Légende #camerflow #tiktok",
                },
                db=db,
            )

        assert call_order == ["creator-info", "dryRun", "create"]
        assert result.provider == "tiktok_zernio"
        assert result.status == "processing"
        assert result.post_id == "zernio-post-42"
        assert result.social_post.status == "processing"
        assert result.social_post.title == "Titre TikTok"
        assert result.social_post.description == "Légende #camerflow #tiktok"
        assert result.social_post.published_at is None

    asyncio.run(run_test())


def test_publication_tiktok_invalide_est_bloquee_avant_tout_appel_zernio():
    async def run_test():
        connection = SimpleNamespace(
            account_id="zernio-account-42",
            creator_info=None,
            creator_info_synced_at=None,
            last_error=None,
        )
        db = FakeDb(existing=connection)
        service = PipelinePublicationService()

        with patch(
            "app.services.pipeline_publication_service.storage_service.get_verified_public_video_url",
            new=AsyncMock(return_value="https://cdn.example/video-42.mp4"),
        ), patch(
            "app.services.pipeline_publication_service.validate_tiktok_video_fps",
            side_effect=ValueError(
                "Publication TikTok bloquée avant envoi : la vidéo est encodée à 15 FPS. "
                "TikTok exige une cadence comprise entre 23 et 60 FPS."
            ),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.get_tiktok_creator_info",
            new=AsyncMock(side_effect=AssertionError("creator-info ne doit pas être appelé")),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.dry_run_post",
            new=AsyncMock(side_effect=AssertionError("dryRun ne doit pas être appelé")),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.create_tiktok_post",
            new=AsyncMock(side_effect=AssertionError("create ne doit pas être appelé")),
        ):
            with pytest.raises(ValueError, match="15 FPS"):
                await service.publish_tiktok_video(
                    user_id="user-1",
                    video_version=make_video(),
                    post_data={"title": "Titre", "description": "Légende"},
                    db=db,
                )

        assert len(db.added) == 1
        assert db.added[0].status == "failed"
        assert "23 et 60 FPS" in db.added[0].error_message

    asyncio.run(run_test())


@pytest.mark.parametrize("status", ["processing", "published"])
def test_publication_tiktok_existante_est_reutilisee_sans_appel_zernio(status):
    async def run_test():
        connection = SimpleNamespace(account_id="zernio-account-42")
        existing_post = SimpleNamespace(
            provider_name="tiktok_zernio",
            status=status,
            post_id="zernio-post-existing",
            post_url="https://tiktok.example/video/existing" if status == "published" else None,
        )
        db = FakeDb(existing=connection, existing_post=existing_post)
        service = PipelinePublicationService()

        with patch(
            "app.services.pipeline_publication_service.storage_service.get_verified_public_video_url",
            new=AsyncMock(side_effect=AssertionError("La vidéo ne doit pas être relue")),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.get_tiktok_creator_info",
            new=AsyncMock(side_effect=AssertionError("creator-info ne doit pas être appelé")),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.dry_run_post",
            new=AsyncMock(side_effect=AssertionError("dryRun ne doit pas être appelé")),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.create_tiktok_post",
            new=AsyncMock(side_effect=AssertionError("create ne doit pas être appelé")),
        ):
            result = await service.publish_tiktok_video(
                user_id="user-1",
                video_version=make_video(),
                post_data={"title": "Titre répété", "description": "Légende répétée"},
                db=db,
            )

        assert result.external_call is False
        assert result.status == status
        assert result.post_id == "zernio-post-existing"
        assert result.social_post is existing_post
        assert db.added == []

    asyncio.run(run_test())


def test_conflit_zernio_409_est_conserve_sur_la_reservation_locale():
    async def run_test():
        from app.services.zernio_client import ZernioAPIError

        connection = SimpleNamespace(
            account_id="zernio-account-42",
            creator_info=None,
            creator_info_synced_at=None,
            last_error=None,
        )
        db = FakeDb(existing=connection)
        service = PipelinePublicationService()

        with patch(
            "app.services.pipeline_publication_service.storage_service.get_verified_public_video_url",
            new=AsyncMock(return_value="https://cdn.example/video-42.mp4"),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.get_tiktok_creator_info",
            new=AsyncMock(return_value={"privacy_level_options": [{"value": "PUBLIC_TO_EVERYONE"}]}),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.dry_run_post",
            new=AsyncMock(return_value={"valid": True}),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.create_tiktok_post",
            new=AsyncMock(
                side_effect=ZernioAPIError(
                    "This exact content is already scheduled, publishing, or was posted to this account within the last 24 hours.",
                    status_code=409,
                )
            ),
        ):
            with pytest.raises(ValueError, match="already scheduled"):
                await service.publish_tiktok_video(
                    user_id="user-1",
                    video_version=make_video(),
                    post_data={"title": "Titre répété", "description": "Légende répétée"},
                    db=db,
                )

        assert len(db.added) == 1
        assert db.added[0].status == "failed"
        assert "already scheduled" in db.added[0].error_message
        assert connection.last_error == db.added[0].error_message

    asyncio.run(run_test())


def test_planification_tiktok_cree_une_file_zernio_sans_appel_externe():
    def run_test():
        from datetime import datetime, timezone

        connection = SimpleNamespace(account_id="zernio-account-42")
        db = FakeDb(existing=connection)
        service = PipelinePublicationService()

        with patch(
            "app.services.pipeline_publication_service.zernio_client.create_tiktok_post",
            new=AsyncMock(side_effect=AssertionError("Zernio ne doit pas publier à la planification")),
        ):
            post = service.schedule_tiktok_video(
                user_id="user-1",
                video_version=make_video(),
                post_data={
                    "title": "Titre planifié",
                    "description": "Légende planifiée #tiktok",
                },
                scheduled_at=datetime(2026, 9, 17, 12, 0, tzinfo=timezone.utc),
                db=db,
            )

        assert post.provider_name == "tiktok_zernio"
        assert post.status == "pending"
        assert post.title == "Titre planifié"
        assert post.description == "Légende planifiée #tiktok"
        assert post.scheduled_at == datetime(2026, 9, 17, 12, 0)

    run_test()


# ─── Messages LinkedIn (type_publication=message_linkedin) ────────────────────


def test_message_linkedin_simule_ne_contacte_pas_linkedin():
    """En SIMULATION, aucun message ne part vers LinkedIn."""

    async def run_test():
        service = PipelinePublicationService()
        manager = Mock()
        manager.get_publisher.side_effect = AssertionError(
            "Aucun publisher ne doit être sollicité en simulation"
        )

        with patch(
            "app.services.pipeline_publication_service.social_publishing_manager",
            manager,
        ):
            result = await service.publish_linkedin_message(
                pipeline_row=make_row(platform="linkedin"),
                message="Message LinkedIn de test",
                db=FakeDb(),
                publication_mode="SIMULATION",
                real_publication_confirmed=False,
            )

        assert result.provider == "linkedin_zernio"
        assert result.mode == "SIMULATION"
        assert result.external_call is False
        assert result.status == "simulated"
        assert result.post_url is None

    asyncio.run(run_test())


def test_message_linkedin_reel_sans_confirmation_est_refuse():
    async def run_test():
        service = PipelinePublicationService()

        with pytest.raises(ValueError, match="Confirmation obligatoire"):
            await service.publish_linkedin_message(
                pipeline_row=make_row(platform="linkedin"),
                message="Message LinkedIn de test",
                db=FakeDb(),
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=False,
            )

    asyncio.run(run_test())


def test_message_linkedin_vide_est_refuse():
    async def run_test():
        service = PipelinePublicationService()

        with pytest.raises(ValueError, match="vide"):
            await service.publish_linkedin_message(
                pipeline_row=make_row(platform="linkedin"),
                message="   ",
                db=FakeDb(),
                publication_mode="SIMULATION",
                real_publication_confirmed=False,
            )

    asyncio.run(run_test())


def test_message_linkedin_reel_confirme_publie_un_post_texte():
    async def run_test():
        connection = SimpleNamespace(
            user_id="user-1",
            account_id="zernio-account-1",
            organization_urn="urn:li:organization:42",
            connection_status="CONNECTED",
            last_error=None,
        )
        db = FakeDb()
        service = PipelinePublicationService()

        with patch.object(
            service,
            "_get_linkedin_connection",
            return_value=connection,
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.dry_run_linkedin_post",
            new=AsyncMock(return_value={"valid": True}),
        ) as dry_run, patch(
            "app.services.pipeline_publication_service.zernio_client.create_linkedin_post",
            new=AsyncMock(
                return_value=SimpleNamespace(
                    status="published",
                    post_id="zernio-post-123",
                    post_url="https://linkedin.example/post/123",
                )
            ),
        ) as create_post:
            result = await service.publish_linkedin_message(
                pipeline_row=make_row(platform="linkedin"),
                message="Message LinkedIn de test",
                db=db,
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )

        assert result.external_call is True
        assert result.status == "published"
        assert result.post_id == "zernio-post-123"
        dry_run.assert_awaited_once()
        create_post.assert_awaited_once_with(
            account_id="zernio-account-1",
            organization_urn="urn:li:organization:42",
            content="Message LinkedIn de test",
        )
        assert db.added[0].provider_name == "linkedin_zernio"

    asyncio.run(run_test())


def test_message_linkedin_sans_compte_connecte_est_refuse():
    async def run_test():
        service = PipelinePublicationService()

        with pytest.raises(ValueError, match="Aucune page LinkedIn entreprise Zernio"):
            await service.publish_linkedin_message(
                pipeline_row=make_row(platform="linkedin"),
                message="Message LinkedIn de test",
                db=FakeDb(existing=None),
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )

    asyncio.run(run_test())


def test_video_linkedin_simulation_ne_contacte_jamais_zernio():
    async def run_test():
        service = PipelinePublicationService()
        db = FakeDb()
        with patch(
            "app.services.pipeline_publication_service.zernio_client.dry_run_linkedin_post",
            new=AsyncMock(side_effect=AssertionError("appel Zernio interdit")),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.create_linkedin_post",
            new=AsyncMock(side_effect=AssertionError("appel Zernio interdit")),
        ):
            result = await service.publish_pipeline_row(
                pipeline_row=make_row(platform="linkedin"),
                video_version=make_video(),
                db=db,
                publication_mode="SIMULATION",
                real_publication_confirmed=False,
            )

        assert result.provider == "linkedin_zernio"
        assert result.external_call is False
        assert db.added[0].provider_name == "linkedin_zernio"

    asyncio.run(run_test())


def test_video_linkedin_reelle_reserve_puis_publie_via_zernio():
    async def run_test():
        service = PipelinePublicationService()
        db = FakeDb()
        connection = SimpleNamespace(
            account_id="account-1",
            organization_urn="urn:li:organization:42",
            last_error=None,
        )
        post_data = {"title": "Titre", "description": "Légende"}
        with patch.object(
            service,
            "_get_linkedin_connection",
            return_value=connection,
        ), patch(
            "app.services.pipeline_publication_service.storage_service.get_verified_public_video_url",
            new=AsyncMock(return_value="https://cdn.example/video.mp4"),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.dry_run_linkedin_post",
            new=AsyncMock(return_value={"valid": True}),
        ) as dry_run, patch(
            "app.services.pipeline_publication_service.zernio_client.create_linkedin_post",
            new=AsyncMock(
                return_value=SimpleNamespace(
                    status="processing",
                    post_id="post-42",
                    post_url=None,
                )
            ),
        ) as create_post:
            result = await service.publish_linkedin_video(
                user_id="user-1",
                video_version=make_video(),
                post_data=post_data,
                db=db,
            )

        assert db.added[0].status == "processing"
        assert result.status == "processing"
        assert result.post_id == "post-42"
        dry_run.assert_awaited_once()
        create_post.assert_awaited_once_with(
            account_id="account-1",
            organization_urn="urn:li:organization:42",
            content="Légende",
            video_url="https://cdn.example/video.mp4",
        )

    asyncio.run(run_test())
