"""Tests de sécurité des URLs vidéo destinées aux providers externes."""

from unittest.mock import AsyncMock, MagicMock, Mock, patch

import httpx
import pytest

from app.services.storage_service import (
    PublicVideoURLUnavailable,
    StorageService,
)


@pytest.fixture
def storage_service() -> StorageService:
    return StorageService()


def test_get_public_video_url_preserves_public_https_url(storage_service):
    url = "https://cdn.example.com/videos/demo.mp4?token=abc"

    assert storage_service.get_public_video_url(url) == url


def test_verify_public_video_url_rejects_404(storage_service):
    response = httpx.Response(404, request=httpx.Request("GET", "https://cdn.example/video.mp4"))
    stream = AsyncMock()
    stream.__aenter__.return_value = response

    client = MagicMock()
    client.stream.return_value = stream
    client.__aenter__ = AsyncMock(return_value=client)

    async def run_test():
        with patch(
            "app.services.storage_service.httpx.AsyncClient",
            return_value=client,
        ), pytest.raises(PublicVideoURLUnavailable, match="HTTP 404"):
            await storage_service.verify_public_video_url(
                "https://cdn.example/video.mp4"
            )

    import asyncio

    asyncio.run(run_test())


def test_get_verified_public_video_url_rebuilds_invalid_historical_url(
    storage_service,
):
    async def run_test():
        with patch.object(
            storage_service,
            "get_public_video_url",
            return_value="https://old.example/video.mp4",
        ), patch.object(
            storage_service,
            "_get_public_video_url_for_object",
            return_value="https://cdn.example/pipeline/video.mp4",
        ), patch.object(
            storage_service,
            "verify_public_video_url",
            new=AsyncMock(
                side_effect=[
                    PublicVideoURLUnavailable("HTTP 404"),
                    None,
                ]
            ),
        ):
            result = await storage_service.get_verified_public_video_url(
                "http://localhost:8000/files/download?object_name=pipeline%2Fvideo.mp4"
            )

        assert result == "https://cdn.example/pipeline/video.mp4"

    import asyncio

    asyncio.run(run_test())


def test_get_public_video_url_rebuilds_mysql_fallback_with_public_api_url(storage_service):
    stored_file = Mock()
    with patch("app.services.storage_service.get_db") as get_db, patch(
        "app.services.storage_service.get_file", return_value=stored_file
    ), patch.dict(
        "os.environ",
        {"PUBLIC_API_URL": "https://api.example.com"},
        clear=False,
    ):
        get_db.return_value = iter([Mock()])

        result = storage_service.get_public_video_url(
            "http://localhost:8000/files/download?object_name=pipeline%2Fvideo.mp4"
        )

    assert result == (
        "https://api.example.com/files/download?"
        "object_name=pipeline%2Fvideo.mp4"
    )


def test_get_public_video_url_rejects_mysql_fallback_without_public_https_url(storage_service):
    with patch("app.services.storage_service.get_db") as get_db, patch(
        "app.services.storage_service.get_file", return_value=Mock()
    ), patch.dict(
        "os.environ",
        {"PUBLIC_API_URL": "http://localhost:8000", "CAMERFLOW_PUBLIC_URL": ""},
        clear=False,
    ):
        get_db.return_value = iter([Mock()])

        with pytest.raises(PublicVideoURLUnavailable, match="HTTPS publique"):
            storage_service.get_public_video_url("internal://pipeline/video.mp4")


def test_get_public_video_url_rejects_private_presigned_endpoint(storage_service):
    with patch("app.services.storage_service.get_db") as get_db, patch(
        "app.services.storage_service.get_file", return_value=None
    ), patch(
        "app.services.storage_service.MINIO_PUBLIC_READ",
        False,
    ), patch(
        "app.services.storage_service.get_presigned_url",
        return_value="https://localhost:9000/videos/pipeline/video.mp4?signature=x",
    ):
        get_db.return_value = iter([Mock()])

        with pytest.raises(PublicVideoURLUnavailable, match="présignée HTTPS"):
            storage_service.get_public_video_url("pipeline/video.mp4")


def test_get_public_video_url_accepts_public_presigned_endpoint(storage_service):
    expected = "https://objects.example.com/videos/pipeline/video.mp4?signature=x"
    with patch("app.services.storage_service.get_db") as get_db, patch(
        "app.services.storage_service.get_file", return_value=None
    ), patch(
        "app.services.storage_service.MINIO_PUBLIC_READ",
        False,
    ), patch(
        "app.services.storage_service.get_presigned_url", return_value=expected
    ):
        get_db.return_value = iter([Mock()])

        assert storage_service.get_public_video_url("pipeline/video.mp4") == expected


def test_get_public_video_url_uses_public_r2_endpoint_without_presigning(storage_service):
    expected = "https://pub-example.r2.dev/pipeline/video.mp4"
    with patch("app.services.storage_service.get_db") as get_db, patch(
        "app.services.storage_service.get_file", return_value=None
    ), patch(
        "app.services.storage_service.MINIO_PUBLIC_READ", True
    ), patch(
        "app.services.storage_service.get_public_url", return_value=expected
    ) as get_public_url, patch(
        "app.services.storage_service.get_presigned_url"
    ) as get_presigned_url:
        get_db.return_value = iter([Mock()])

        assert storage_service.get_public_video_url("pipeline/video.mp4") == expected

    get_public_url.assert_called_once_with(storage_service.bucket_name, "pipeline/video.mp4")
    get_presigned_url.assert_not_called()


def test_get_public_video_url_rejects_non_https_public_r2_endpoint(storage_service):
    with patch("app.services.storage_service.get_db") as get_db, patch(
        "app.services.storage_service.get_file", return_value=None
    ), patch(
        "app.services.storage_service.MINIO_PUBLIC_READ", True
    ), patch(
        "app.services.storage_service.get_public_url",
        return_value="http://pub-example.r2.dev/pipeline/video.mp4",
    ):
        get_db.return_value = iter([Mock()])

        with pytest.raises(PublicVideoURLUnavailable, match="HTTPS publique"):
            storage_service.get_public_video_url("pipeline/video.mp4")


def test_extract_storage_object_name_strips_duplicated_bucket_segment():
    """Une URL publique R2 complétée par le bucket doit redevener une clé nue.

    Le domaine ``*.r2.dev`` est déjà mappé sur le bucket : l'URL réellement
    servie ne contient pas son nom. Les URLs historiques qui l'ajoutaient
    renvoyaient HTTP 404 et bloquaient la publication TikTok.
    """
    from app.services.storage_service import _extract_storage_object_name

    url = (
        "https://pub-example.r2.dev/camerflow-videos/pipeline/"
        "batches/b1/r1/video.mp4?X-Amz-Signature=abc"
    )

    assert _extract_storage_object_name(url, "camerflow-videos") == (
        "pipeline/batches/b1/r1/video.mp4"
    )


def test_extract_storage_object_name_keeps_nested_bucket_like_segment():
    """Un segment homonyme plus profond ne doit pas être supprimé."""
    from app.services.storage_service import _extract_storage_object_name

    url = "https://cdn.example.com/pipeline/camerflow-videos/video.mp4"

    assert _extract_storage_object_name(url, "camerflow-videos") == (
        "pipeline/camerflow-videos/video.mp4"
    )


def test_get_public_video_url_appends_video_mp4_for_render_directory(storage_service):
    """Une clé désignant le dossier de rendu vise implicitement ``video.mp4``.

    C'est le chemin de réparation emprunté par ``get_verified_public_video_url``
    lorsqu'une URL historique répond 404 : la clé est réévaluée à partir de la
    source de stockage.
    """
    with patch("app.services.storage_service.get_db") as get_db, patch(
        "app.services.storage_service.get_file", return_value=None
    ), patch(
        "app.services.storage_service.MINIO_PUBLIC_READ", True
    ), patch(
        "app.services.storage_service.get_public_url",
        return_value="https://pub-example.r2.dev/pipeline/batches/b1/r1/video.mp4",
    ) as get_public_url:
        get_db.return_value = iter([Mock()])

        storage_service._get_public_video_url_for_object(
            "pipeline/batches/b1/r1/",
        )

    get_public_url.assert_called_once_with(
        storage_service.bucket_name,
        "pipeline/batches/b1/r1/video.mp4",
    )


def test_get_verified_public_video_url_repairs_duplicated_bucket_url(storage_service):
    """Bout en bout : une URL avec bucket dupliqué est réparée puis vérifiée."""
    broken = (
        "https://pub-example.r2.dev/camerflow-videos/pipeline/batches/b1/r1/"
        "video.mp4?X-Amz-Signature=obsolete"
    )

    async def run_test():
        with patch.object(
            storage_service,
            "verify_public_video_url",
            new=AsyncMock(
                side_effect=[
                    PublicVideoURLUnavailable("HTTP 404"),
                    None,
                ]
            ),
        ), patch.object(
            storage_service,
            "_get_public_video_url_for_object",
            return_value="https://pub-example.r2.dev/pipeline/batches/b1/r1/video.mp4",
        ) as rebuild:
            result = await storage_service.get_verified_public_video_url(broken)

        rebuild.assert_called_once_with(
            "pipeline/batches/b1/r1/video.mp4",
            24,
        )
        assert result == (
            "https://pub-example.r2.dev/pipeline/batches/b1/r1/video.mp4"
        )

    import asyncio

    asyncio.run(run_test())


def test_get_presigned_url_never_signs_with_public_read_domain():
    """Le domaine public de lecture ne sait pas signer : la signature utilise S3.

    ``MINIO_EXTERNAL_ENDPOINT`` peut légitimement pointer sur ``*.r2.dev`` pour
    la lecture, mais une URL présignée calculée sur cet hôte est rejetée en
    HTTP 404 par Cloudflare R2.
    """
    from app.core.minio_client import MINIO_BUCKET, get_presigned_url

    url = get_presigned_url(MINIO_BUCKET, "pipeline/batches/b1/r1/video.mp4", 60)
    host = url.split("://", 1)[1].split("/", 1)[0]

    assert not host.lower().endswith(".r2.dev")


def test_verify_public_video_url_retries_transient_timeout(storage_service):
    """Une microcoupure réseau ne doit pas condamner une vidéo réellement servie.

    Le ``ReadTimeout`` observé en production portait un message vide, rendant le
    diagnostic impossible et la publication échouait alors que l'URL répondait.
    """
    healthy_response = MagicMock()
    healthy_response.status_code = 206
    healthy_response.headers = {"content-type": "video/mp4"}

    async def _chunks(chunk_size=None):
        yield b"\x00"

    healthy_response.aiter_bytes = _chunks

    healthy_stream = MagicMock()
    healthy_stream.__aenter__ = AsyncMock(return_value=healthy_response)

    client = MagicMock()
    client.__aenter__ = AsyncMock(return_value=client)
    client.stream.side_effect = [
        httpx.ReadTimeout(""),
        healthy_stream,
    ]

    async def run_test():
        with patch(
            "app.services.storage_service.httpx.AsyncClient",
            return_value=client,
        ), patch.object(storage_service, "_PREFLIGHT_BACKOFF_SECONDS", 0):
            await storage_service.verify_public_video_url(
                "https://cdn.example/video.mp4"
            )

        assert client.stream.call_count == 2

    import asyncio

    asyncio.run(run_test())


def test_verify_public_video_url_reports_exception_class_on_empty_message(storage_service):
    """Le diagnostic conserve le type d'erreur quand son message est vide."""
    client = MagicMock()
    client.__aenter__ = AsyncMock(return_value=client)
    client.stream.side_effect = httpx.ReadTimeout("")

    async def run_test():
        with patch(
            "app.services.storage_service.httpx.AsyncClient",
            return_value=client,
        ), patch.object(storage_service, "_PREFLIGHT_BACKOFF_SECONDS", 0):
            with pytest.raises(PublicVideoURLUnavailable, match="ReadTimeout"):
                await storage_service.verify_public_video_url(
                    "https://cdn.example/video.mp4"
                )

    import asyncio

    asyncio.run(run_test())
