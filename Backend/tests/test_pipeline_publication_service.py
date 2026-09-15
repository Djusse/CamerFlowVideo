"""Tests de sécurité et d'idempotence de la publication Pipeline V2."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.services.pipeline_publication_service import PipelinePublicationService


class FakeQuery:
    def __init__(self, value=None):
        self.value = value

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def first(self):
        return self.value


class FakeDb:
    def __init__(self, existing=None):
        self.existing = existing
        self.added = []
        self.commit_count = 0

    def query(self, _model):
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


def test_publication_simulee_existante_est_idempotente_meme_apres_activation_du_reel():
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
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )

        assert result.status == "simulated"
        assert result.external_call is False
        assert result.social_post is existing
        real_manager.publish_to_platforms.assert_not_awaited()
        assert db.added == []

    import asyncio

    asyncio.run(run_test())
