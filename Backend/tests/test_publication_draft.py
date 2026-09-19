"""Tests du brouillon de publication et de la non-régradation du statut.

Couvre :

- la séparation légende / hashtags (``split_caption``),
- l'extraction des hashtags des termes validés (``terms_hashtags``),
- la construction du brouillon pour un projet vidéo et un projet message LinkedIn,
- l'endpoint ``GET /social/publication-draft`` (y compris le 404),
- la non-régression du statut ``PUBLISHED`` lors d'une republication.

Ces tests sont purement unitaires : la base SQLite est en mémoire et aucune
plateforme sociale n'est réellement contactée.
"""

import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.v1.endpoints.social import (
    PublishVideoRequest,
    get_publication_draft,
    publish_video,
)
from app.models.base import Base
from app.models.enums import VideoFormat, VideoStatus
from app.models.generation_params import GenerationParams
from app.models.pipeline import PipelineBatch, PipelineRow, PipelineStatus
from app.models.project import Project, PublicationType, WorkflowStatus
from app.models.social_oauth import SocialPost
from app.models.user import User
from app.models.video_version import VideoVersion
from app.services.publication_draft import (
    PLATFORM_LIMITS,
    build_publication_draft,
    split_caption,
    terms_hashtags,
)


# ---------------------------------------------------------------------------
# Fixtures et utilitaires
# ---------------------------------------------------------------------------

@pytest.fixture()
def db_session():
    """Session SQLite en mémoire, isolée pour chaque test."""
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def _make_user(session, email="draft@test.com"):
    user = User(
        id=str(uuid.uuid4()),
        email=email,
        name="Draft Test",
        hashed_password="hash",
        role="user",
    )
    session.add(user)
    session.commit()
    return user


def _make_project(
    session,
    user,
    *,
    publication_type=PublicationType.VIDEO,
    platforms=None,
    name="Projet Test",
    status=WorkflowStatus.VIDEO_READY,
):
    project = Project(
        id=str(uuid.uuid4()),
        name=name,
        status=status,
        publication_type=publication_type,
        platforms=platforms or ["tiktok"],
        user_id=user.id,
    )
    session.add(project)
    session.commit()
    return project


def _make_pipeline_row(
    session,
    user,
    project,
    *,
    caption=None,
    script=None,
    video_url=None,
    plateforme="tiktok",
    type_publication="video",
    status=PipelineStatus.PUBLISHED,
):
    batch = PipelineBatch(
        id=str(uuid.uuid4()),
        user_id=user.id,
        filename="test.xlsx",
        total_rows=1,
    )
    row = PipelineRow(
        id=str(uuid.uuid4()),
        batch_id=batch.id,
        user_id=user.id,
        project_id=project.id,
        row_number=1,
        id_video="VID-1",
        type_publication=type_publication,
        plateforme_cible=plateforme,
        status=status,
        current_step="published",
        caption=caption,
        script=script,
        video_url=video_url,
    )
    session.add(batch)
    session.add(row)
    session.commit()
    return row


def _make_video(session, project, *, video_url="http://minio/video.mp4"):
    video = VideoVersion(
        version=1,
        video_url=video_url,
        status=VideoStatus.READY,
        bucket_name="pipeline",
        project_id=project.id,
    )
    session.add(video)
    session.commit()
    session.refresh(video)
    return video


def _set_terms(session, project, terms):
    params = GenerationParams(
        format=VideoFormat.PORTRAIT_HD,
        duration_target_sec=30,
        project_id=project.id,
        extracted_terms=terms,
    )
    session.add(params)
    session.commit()
    return params


# ---------------------------------------------------------------------------
# split_caption
# ---------------------------------------------------------------------------

class TestSplitCaption:
    def test_none_and_empty_return_empty_pair(self):
        assert split_caption(None) == ("", "")
        assert split_caption("") == ("", "")

    def test_text_without_hashtags(self):
        assert split_caption("Une simple légende.") == ("Une simple légende.", "")

    def test_hashtags_line_is_extracted(self):
        text, tags = split_caption("Mon texte\n\n#video #ia #demo")
        assert text == "Mon texte"
        assert tags == "#video #ia #demo"

    def test_multiple_hashtag_lines_are_merged(self):
        text, tags = split_caption("Titre\n#a #b\n#c")
        assert text == "Titre"
        assert tags == "#a #b #c"

    def test_inline_hashtag_is_not_stripped(self):
        # Un hashtag noyé dans une phrase reste dans le texte : on ne
        # détruit jamais le message de l'utilisateur.
        text, tags = split_caption("Regardez #video c'est top")
        assert text == "Regardez #video c'est top"
        assert tags == ""

    def test_preserves_internal_line_breaks(self):
        text, tags = split_caption("Ligne 1\nLigne 2\n\n#x")
        assert text == "Ligne 1\nLigne 2"
        assert tags == "#x"


# ---------------------------------------------------------------------------
# terms_hashtags
# ---------------------------------------------------------------------------

class TestTermsHashtags:
    def test_none_returns_empty(self):
        assert terms_hashtags(None) == ""
        assert terms_hashtags({}) == ""

    def test_list_is_joined(self):
        assert terms_hashtags({"hashtags_suggeres": ["#a", "#b"]}) == "#a #b"

    def test_string_is_trimmed(self):
        assert terms_hashtags({"hashtags_suggeres": "  #a #b  "}) == "#a #b"

    def test_fallback_key_hashtags(self):
        assert terms_hashtags({"hashtags": "#solo"}) == "#solo"


# ---------------------------------------------------------------------------
# PLATFORM_LIMITS
# ---------------------------------------------------------------------------

class TestPlatformLimits:
    def test_expected_platforms_present(self):
        assert set(PLATFORM_LIMITS) == {"youtube", "linkedin", "tiktok"}

    def test_youtube_has_title_and_description(self):
        assert PLATFORM_LIMITS["youtube"]["title"] == 100
        assert PLATFORM_LIMITS["youtube"]["description"] == 5000

    def test_limits_are_positive_integers(self):
        for platform, limits in PLATFORM_LIMITS.items():
            for field, value in limits.items():
                assert isinstance(value, int) and value > 0, (platform, field)


# ---------------------------------------------------------------------------
# build_publication_draft
# ---------------------------------------------------------------------------

class TestBuildPublicationDraftVideo:
    def test_prefills_caption_and_hashtags_from_pipeline_row(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user)
        _make_pipeline_row(
            db_session, user, project, caption="Ma super vidéo\n\n#ia #demo"
        )

        draft = build_publication_draft(db_session, project)

        assert draft["caption"] == "Ma super vidéo"
        assert draft["hashtags"] == "#ia #demo"
        assert draft["publication_type"] == "video"
        assert draft["platform"] == "tiktok"

    def test_falls_back_to_validated_terms_when_no_pipeline_caption(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user)
        _set_terms(
            db_session,
            project,
            {"nom_produit": "CamerFlow", "legende": "Découvrez notre solution", "hashtags_suggeres": ["#saas"]},
        )

        draft = build_publication_draft(db_session, project)

        assert draft["caption"] == "Découvrez notre solution"
        assert draft["hashtags"] == "#saas"
        assert draft["title"] == "CamerFlow"

    def test_title_defaults_to_project_name(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user, name="Mon Projet")

        draft = build_publication_draft(db_session, project)

        assert draft["title"] == "Mon Projet"

    def test_platform_falls_back_to_project_platforms(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user, platforms=["linkedin"])

        draft = build_publication_draft(db_session, project)

        assert draft["platform"] == "linkedin"

    def test_creates_video_version_from_pipeline_row_url(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user)
        row = _make_pipeline_row(
            db_session,
            user,
            project,
            video_url="http://minio/pipeline-output.mp4",
        )

        draft = build_publication_draft(db_session, project)

        assert draft["video_url"] == row.video_url
        assert draft["video_version_id"]
        linked = db_session.query(VideoVersion).filter(
            VideoVersion.project_id == project.id,
            VideoVersion.video_url == row.video_url,
        ).one()
        assert linked.provider == "pipeline_v2"
        assert linked.status == VideoStatus.READY

    def test_resolves_latest_video_by_default(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user)
        _make_video(db_session, project, video_url="http://minio/old.mp4")
        latest = _make_video(db_session, project, video_url="http://minio/new.mp4")

        draft = build_publication_draft(db_session, project)

        assert draft["video_url"] == "http://minio/new.mp4"
        assert draft["video_version_id"] == latest.uuid

    def test_resolves_explicit_video_version_by_uuid(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user)
        older = _make_video(db_session, project, video_url="http://minio/old.mp4")
        _make_video(db_session, project, video_url="http://minio/new.mp4")

        draft = build_publication_draft(
            db_session, project, video_version_id=older.uuid
        )

        assert draft["video_url"] == "http://minio/old.mp4"

    def test_includes_limits_and_recent_posts(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user)
        video = _make_video(db_session, project)
        db_session.add(
            SocialPost(
                id=str(uuid.uuid4()),
                user_id=user.id,
                video_version_id=video.id,
                project_id=project.id,
                provider_name="tiktok",
                status="published",
                post_url="https://tiktok.com/@x/video/1",
                title="Titre",
            )
        )
        db_session.commit()

        draft = build_publication_draft(db_session, project)

        assert draft["limits"] == PLATFORM_LIMITS
        assert len(draft["last_posts"]) == 1
        assert draft["last_posts"][0]["platform"] == "tiktok"
        assert draft["last_posts"][0]["post_url"] == "https://tiktok.com/@x/video/1"

    def test_deduplicates_tiktok_attempts_for_same_video_version(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user)
        video = _make_video(db_session, project)
        older = SocialPost(
            id=str(uuid.uuid4()),
            user_id=user.id,
            video_version_id=video.id,
            project_id=project.id,
            provider_name="tiktok_zernio",
            status="failed",
            error_message="HTTP 409",
        )
        newer = SocialPost(
            id=str(uuid.uuid4()),
            user_id=user.id,
            video_version_id=video.id,
            project_id=project.id,
            provider_name="tiktok_zernio",
            status="processing",
            post_id="zernio-post-current",
        )
        db_session.add_all([older, newer])
        db_session.commit()

        draft = build_publication_draft(db_session, project)

        tiktok_posts = [
            item for item in draft["last_posts"]
            if item["platform"] == "tiktok_zernio"
        ]
        assert len(tiktok_posts) == 1
        assert tiktok_posts[0]["status"] == "processing"
        assert tiktok_posts[0]["provider_post_id"] == "zernio-post-current"


class TestBuildPublicationDraftLinkedInMessage:
    def test_message_is_exposed_and_used_as_caption(self, db_session):
        user = _make_user(db_session)
        project = _make_project(
            db_session,
            user,
            publication_type=PublicationType.MESSAGE_LINKEDIN,
            platforms=["linkedin"],
        )
        _make_pipeline_row(
            db_session,
            user,
            project,
            script="Bonjour à tous\n\n#linkedin #ia",
            type_publication="message_linkedin",
            plateforme="linkedin",
        )

        draft = build_publication_draft(db_session, project)

        assert draft["publication_type"] == "message_linkedin"
        assert draft["message"] == "Bonjour à tous\n\n#linkedin #ia"
        assert draft["caption"] == "Bonjour à tous"
        assert draft["hashtags"] == "#linkedin #ia"

    def test_message_is_none_without_pipeline_row(self, db_session):
        user = _make_user(db_session)
        project = _make_project(
            db_session, user, publication_type=PublicationType.MESSAGE_LINKEDIN
        )

        draft = build_publication_draft(db_session, project)

        assert draft["message"] is None


# ---------------------------------------------------------------------------
# Endpoint GET /social/publication-draft
# ---------------------------------------------------------------------------

class TestPublicationDraftEndpoint:
    def test_returns_draft_for_owner(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user)
        _make_pipeline_row(db_session, user, project, caption="Texte\n#tag")

        result = asyncio.run(
            get_publication_draft(
                project_id=project.id, video_version_id=None, db=db_session, current_user=user
            )
        )

        assert result["project_id"] == project.id
        assert result["caption"] == "Texte"
        assert result["hashtags"] == "#tag"

    def test_raises_404_for_foreign_project(self, db_session):
        owner = _make_user(db_session, email="owner@test.com")
        intruder = _make_user(db_session, email="intruder@test.com")
        project = _make_project(db_session, owner)

        with pytest.raises(HTTPException) as exc:
            asyncio.run(
                get_publication_draft(
                    project_id=project.id,
                    video_version_id=None,
                    db=db_session,
                    current_user=intruder,
                )
            )

        assert exc.value.status_code == 404


# ---------------------------------------------------------------------------
# Non-régression du statut PUBLISHED dans publish_video
# ---------------------------------------------------------------------------

def _publish(db_session, user, project, video, *, scheduled_at=None):
    request = PublishVideoRequest(
        video_version_id=str(video.id),
        platforms=["tiktok"],
        title="Titre",
        scheduled_at=scheduled_at,
    )
    with patch(
        "app.api.v1.endpoints.social.social_publishing_manager.publish_to_platforms",
        new_callable=AsyncMock,
        return_value=[],
    ):
        return asyncio.run(publish_video(request=request, db=db_session, current_user=user))


class TestPublishVideoStatusNonRegression:
    def test_never_downgrades_a_published_project(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user, status=WorkflowStatus.PUBLISHED)
        video = _make_video(db_session, project)

        _publish(db_session, user, project, video)

        db_session.refresh(project)
        assert project.status == WorkflowStatus.PUBLISHED

    def test_immediate_publish_marks_project_published(self, db_session):
        user = _make_user(db_session)
        project = _make_project(db_session, user, status=WorkflowStatus.VIDEO_READY)
        video = _make_video(db_session, project)

        _publish(db_session, user, project, video)

        db_session.refresh(project)
        assert project.status == WorkflowStatus.PUBLISHED

    def test_scheduled_publish_keeps_script_validated(self, db_session):
        from datetime import datetime, timedelta

        user = _make_user(db_session)
        project = _make_project(db_session, user, status=WorkflowStatus.VIDEO_READY)
        video = _make_video(db_session, project)

        _publish(
            db_session,
            user,
            project,
            video,
            scheduled_at=datetime.utcnow() + timedelta(days=1),
        )

        db_session.refresh(project)
        assert project.status == WorkflowStatus.SCRIPT_VALIDATED

    def test_missing_video_raises_404(self, db_session):
        user = _make_user(db_session)
        _make_project(db_session, user)

        with pytest.raises(HTTPException) as exc:
            asyncio.run(
                publish_video(
                    request=PublishVideoRequest(
                        video_version_id="999999", platforms=["tiktok"], title="T"
                    ),
                    db=db_session,
                    current_user=user,
                )
            )

        assert exc.value.status_code == 404
