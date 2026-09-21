"""Tests unitaires du client Zernio et du chemin TikTok en simulation."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.services.pipeline_publication_service import PipelinePublicationService
from app.services.oauth_service import oauth_manager
from app.services.social_publishing import social_publishing_manager
from app.services.zernio_client import ZernioAPIError, ZernioClient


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


def test_get_tiktok_connect_url_calls_authenticated_api_and_returns_auth_url():
    async def run_test():
        client = ZernioClient(
            api_key="test-key",
            base_url="https://zernio.example/api/v1",
        )
        client._request = AsyncMock(
            return_value=(
                200,
                {"authUrl": "https://connect.zernio.example/oauth/tiktok"},
            )
        )

        auth_url = await client.get_tiktok_connect_url(
            profile_id=" profile-42 ",
            redirect_uri="https://camerflow.example/oauth/callback",
        )

        assert auth_url == "https://connect.zernio.example/oauth/tiktok"
        client._request.assert_awaited_once_with(
            "GET",
            "connect/tiktok",
            params={
                "profileId": "profile-42",
                "redirect_url": "https://camerflow.example/oauth/callback",
            },
        )

    asyncio.run(run_test())


def test_get_tiktok_connect_url_rejects_response_without_auth_url():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(return_value=(200, {"profileId": "profile-42"}))

        with pytest.raises(ZernioAPIError, match="authUrl"):
            await client.get_tiktok_connect_url(profile_id="profile-42")

    asyncio.run(run_test())


def test_validate_public_tiktok_capabilities_accepts_public_value_object():
    ZernioClient.validate_public_tiktok_capabilities(
        {
            "privacyLevelOptions": [
                {"value": "SELF_ONLY"},
                {"value": "PUBLIC_TO_EVERYONE"},
            ],
            "canPost": True,
        }
    )


def test_validate_public_tiktok_capabilities_rejects_private_only_account():
    with pytest.raises(ZernioAPIError, match="visibilité publique"):
        ZernioClient.validate_public_tiktok_capabilities(
            {"privacy_level_options": ["SELF_ONLY"]}
        )


def test_validate_public_tiktok_capabilities_rejects_account_that_cannot_post():
    with pytest.raises(ZernioAPIError, match="n'est pas autorisé"):
        ZernioClient.validate_public_tiktok_capabilities(
            {"privacy_level_options": ["PUBLIC_TO_EVERYONE"], "can_post": False}
        )


def test_build_tiktok_post_payload_requires_directly_downloadable_https_url():
    with pytest.raises(ValueError, match="URL vidéo HTTPS"):
        ZernioClient.build_tiktok_post_payload(
            account_id="account-42",
            video_url="http://localhost:8000/videos/42.mp4",
            caption="Test",
        )


def test_build_tiktok_post_payload_contains_public_consent_and_dry_run_flags():
    payload = ZernioClient.build_tiktok_post_payload(
        account_id="account-42",
        video_url="https://cdn.example/videos/42.mp4",
        caption="Une légende",
        title="Titre de test",
        dry_run=True,
        publish_now=False,
        is_aigc=True,
    )

    assert payload["platforms"] == [
        {
            "platform": "tiktok",
            "accountId": "account-42",
            "platformSpecificData": {
                "privacyLevel": "PUBLIC_TO_EVERYONE",
                "allowComment": True,
                "allowDuet": True,
                "allowStitch": True,
                "contentPreviewConfirmed": True,
                "expressConsentGiven": True,
                "mediaType": "video",
                "videoMadeWithAi": True,
            },
        }
    ]
    assert payload["mediaItems"] == [
        {
            "type": "video",
            "url": "https://cdn.example/videos/42.mp4",
            "mimeType": "video/mp4",
        }
    ]
    assert payload["dryRun"] is True
    assert payload["publishNow"] is False


def test_dry_run_post_sends_non_publishing_payload():
    async def run_test():
        client = ZernioClient(api_key="test-key", base_url="https://zernio.example/api/v1")
        client._request = AsyncMock(return_value=(200, {"valid": True}))

        result = await client.dry_run_post(
            account_id="account-42",
            video_url="https://cdn.example/videos/42.mp4",
            caption="Test",
        )

        assert result == {"valid": True}
        client._request.assert_awaited_once()
        method, path = client._request.await_args.args
        payload = client._request.await_args.kwargs["payload"]
        assert method == "POST"
        assert path == "posts"
        assert payload["dryRun"] is True
        assert payload["publishNow"] is False

    asyncio.run(run_test())


def test_create_tiktok_post_normalizes_processing_response_http_201():
    async def run_test():
        client = ZernioClient(api_key="test-key", base_url="https://zernio.example/api/v1")
        client._request = AsyncMock(
            return_value=(
                201,
                {
                    "postId": "zernio-post-42",
                    "status": "processing",
                    "tiktokUrl": "https://tiktok.example/@demo/video/42",
                },
            )
        )

        result = await client.create_tiktok_post(
            account_id="account-42",
            video_url="https://cdn.example/videos/42.mp4",
            caption="Test",
        )

        assert result.post_id == "zernio-post-42"
        assert result.status == "processing"
        assert result.post_url == "https://tiktok.example/@demo/video/42"

    asyncio.run(run_test())


def test_create_tiktok_post_rejects_failed_partial_response_http_207():
    async def run_test():
        client = ZernioClient(api_key="test-key", base_url="https://zernio.example/api/v1")
        client._request = AsyncMock(
            return_value=(207, {"id": "zernio-post-42", "status": "failed"})
        )

        with pytest.raises(ZernioAPIError, match="refusé"):
            await client.create_tiktok_post(
                account_id="account-42",
                video_url="https://cdn.example/videos/42.mp4",
                caption="Test",
            )

    asyncio.run(run_test())


def test_create_tiktok_post_exposes_tiktok_reason_from_http_207_response():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(
            return_value=(
                207,
                {
                    "post": {
                        "_id": "zernio-post-45",
                        "status": "failed",
                        "platforms": [
                            {
                                "platform": "tiktok",
                                "status": "failed",
                                "errorMessage": "TikTok exige un compte autorisé à publier publiquement",
                            }
                        ],
                    }
                },
            )
        )

        with pytest.raises(
            ZernioAPIError,
            match="TikTok exige un compte autorisé à publier publiquement",
        ) as error:
            await client.create_tiktok_post(
                account_id="account-42",
                video_url="https://cdn.example/videos/42.mp4",
                caption="Test",
            )

        assert error.value.status_code == 207
        assert error.value.payload["post"]["platforms"][0]["errorMessage"]

    asyncio.run(run_test())


def test_get_post_status_normalizes_published_tiktok_platform_and_public_url():
    async def run_test():
        client = ZernioClient(
            api_key="test-key",
            base_url="https://zernio.example/api/v1",
        )
        client._request = AsyncMock(
            return_value=(
                200,
                {
                    "post": {
                        "_id": "zernio-post-42",
                        "status": "published",
                        "platforms": [
                            {
                                "platform": "tiktok",
                                "status": "published",
                                "platformPostId": "tiktok-native-42",
                                "platformPostUrl": "https://www.tiktok.com/@demo/video/42",
                                "publishedAt": "2026-09-16T02:45:00Z",
                            }
                        ],
                    }
                },
            )
        )

        result = await client.get_post_status(post_id=" zernio-post-42 ")

        assert result.post_id == "zernio-post-42"
        assert result.status == "published"
        assert result.post_url == "https://www.tiktok.com/@demo/video/42"
        assert result.published_at == "2026-09-16T02:45:00Z"
        assert result.error is None
        client._request.assert_awaited_once_with("GET", "posts/zernio-post-42")

    asyncio.run(run_test())


def test_get_post_status_normalizes_tiktok_processing_without_public_url():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(
            return_value=(
                200,
                {
                    "post": {
                        "_id": "zernio-post-43",
                        "status": "publishing",
                        "platforms": [
                            {
                                "platform": "tiktok",
                                "status": "processing",
                                "platformPostId": "tiktok-native-43",
                                "platformPostUrl": None,
                            }
                        ],
                    }
                },
            )
        )

        result = await client.get_post_status(post_id="zernio-post-43")

        assert result.post_id == "zernio-post-43"
        assert result.status == "processing"
        assert result.post_url is None
        assert result.error is None

    asyncio.run(run_test())


def test_get_post_status_normalizes_tiktok_failure_message():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(
            return_value=(
                200,
                {
                    "post": {
                        "_id": "zernio-post-44",
                        "status": "failed",
                        "platforms": [
                            {
                                "platform": "tiktok",
                                "status": "failed",
                                "errorMessage": "TikTok a refusé la publication",
                                "platformPostUrl": "https://www.tiktok.com/@demo/video/44",
                            }
                        ],
                    }
                },
            )
        )

        result = await client.get_post_status(post_id="zernio-post-44")

        assert result.post_id == "zernio-post-44"
        assert result.status == "failed"
        assert result.post_url is None
        assert result.error == "TikTok a refusé la publication"

    asyncio.run(run_test())


def test_get_post_status_rejects_missing_post_id():
    async def run_test():
        client = ZernioClient(api_key="test-key")

        with pytest.raises(ValueError, match="post_id Zernio obligatoire"):
            await client.get_post_status(post_id=" ")

        client._request.assert_not_awaited() if isinstance(client._request, AsyncMock) else None

    asyncio.run(run_test())


def test_pipeline_tiktok_simulation_ne_lit_pas_la_configuration_zernio():
    async def run_test():
        service = PipelinePublicationService()
        db = FakeDb()
        row = SimpleNamespace(
            id="row-1",
            user_id="user-1",
            project_id="project-1",
            id_video="video-1",
            plateforme_cible="tiktok",
            caption="Une légende",
            script="Un script",
        )
        video = SimpleNamespace(
            id=42,
            uuid="video-uuid-42",
            project_id="project-1",
            video_url="internal://video-42.mp4",
        )

        with patch(
            "app.services.pipeline_publication_service.zernio_client.get_tiktok_creator_info",
            new=AsyncMock(side_effect=AssertionError("Zernio ne doit pas être appelé en simulation")),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.dry_run_post",
            new=AsyncMock(side_effect=AssertionError("dryRun externe interdit en simulation")),
        ), patch(
            "app.services.pipeline_publication_service.zernio_client.create_tiktok_post",
            new=AsyncMock(side_effect=AssertionError("publication externe interdite en simulation")),
        ):
            result = await service.publish_pipeline_row(
                pipeline_row=row,
                video_version=video,
                db=db,
                publication_mode="SIMULATION",
                real_publication_confirmed=False,
            )

        assert result.provider == "tiktok_zernio"
        assert result.mode == "SIMULATION"
        assert result.external_call is False
        assert result.status == "simulated"
        assert db.added[0].error_message == "Simulation locale Zernio : aucun appel externe effectué."

    asyncio.run(run_test())


def test_get_linkedin_connect_url_uses_profile_and_redirect():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(
            return_value=(200, {"authUrl": "https://connect.example/linkedin"})
        )
        result = await client.get_linkedin_connect_url(
            profile_id=" profile-42 ",
            redirect_uri="https://camerflow.example/auth/callback",
        )
        assert result == "https://connect.example/linkedin"
        client._request.assert_awaited_once_with(
            "GET",
            "connect/linkedin",
            params={
                "profileId": "profile-42",
                "redirect_url": "https://camerflow.example/auth/callback",
            },
        )

    asyncio.run(run_test())


def test_list_linkedin_accounts_filters_other_platforms():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(
            return_value=(
                200,
                {
                    "accounts": [
                        {"_id": "li-1", "platform": "linkedin"},
                        {"_id": "tt-1", "platform": "tiktok"},
                    ]
                },
            )
        )
        assert await client.list_linkedin_accounts(profile_id="profile-1") == [
            {"_id": "li-1", "platform": "linkedin"}
        ]

    asyncio.run(run_test())


def test_get_linkedin_organizations_normalizes_wrapped_list():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(
            return_value=(
                200,
                {
                    "organizations": [
                        {
                            "organizationUrn": "urn:li:organization:42",
                            "name": "CamerFlow",
                        }
                    ]
                },
            )
        )
        organizations = await client.get_linkedin_organizations(
            account_id="account-1"
        )
        assert organizations[0]["organizationUrn"] == "urn:li:organization:42"
        client._request.assert_awaited_once_with(
            "GET", "accounts/account-1/linkedin-organizations"
        )

    asyncio.run(run_test())


def test_build_linkedin_text_and_video_payload_targets_company_page():
    text_payload = ZernioClient.build_linkedin_post_payload(
        account_id="account-1",
        organization_urn="urn:li:organization:42",
        content="Message",
    )
    assert text_payload["platforms"][0] == {
        "platform": "linkedin",
        "accountId": "account-1",
        "platformSpecificData": {
            "organizationUrn": "urn:li:organization:42"
        },
    }
    assert "mediaItems" not in text_payload

    video_payload = ZernioClient.build_linkedin_post_payload(
        account_id="account-1",
        organization_urn="urn:li:organization:42",
        content="Vidéo",
        video_url="https://cdn.example/video.mp4",
    )
    assert video_payload["mediaItems"][0]["type"] == "video"


def test_create_linkedin_post_accepts_http_207_and_public_url():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(
            return_value=(
                207,
                {
                    "post": {
                        "_id": "post-42",
                        "status": "publishing",
                        "platforms": [
                            {
                                "platform": "linkedin",
                                "status": "published",
                                "platformPostUrl": "https://linkedin.com/feed/update/42",
                            }
                        ],
                    }
                },
            )
        )
        result = await client.create_linkedin_post(
            account_id="account-1",
            organization_urn="urn:li:organization:42",
            content="Message",
        )
        assert result.status == "published"
        assert result.post_url == "https://linkedin.com/feed/update/42"

    asyncio.run(run_test())


def test_get_post_status_selects_linkedin_platform_result():
    async def run_test():
        client = ZernioClient(api_key="test-key")
        client._request = AsyncMock(
            return_value=(
                200,
                {
                    "post": {
                        "_id": "post-43",
                        "status": "publishing",
                        "platforms": [
                            {"platform": "tiktok", "status": "processing"},
                            {
                                "platform": "linkedin",
                                "status": "published",
                                "platformPostUrl": "https://linkedin.example/post/43",
                            },
                        ],
                    }
                },
            )
        )
        result = await client.get_post_status(
            post_id="post-43",
            platform="linkedin",
        )
        assert result.status == "published"
        assert result.post_url == "https://linkedin.example/post/43"

    asyncio.run(run_test())


def test_linkedin_direct_is_not_registered_as_connectable_or_publishable():
    assert "linkedin" not in oauth_manager.providers
    assert "linkedin" not in social_publishing_manager.publishers
