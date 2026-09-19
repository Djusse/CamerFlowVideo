"""Non-régression du circuit de publication YouTube en mode Excel (Pipeline V2).

Ces tests verrouillent les exigences suivantes :

1. Une ligne ``plateforme_cible='YouTube'`` doit réellement cibler YouTube, que
   la publication vienne du mode Excel ou du mode manuel. Le vocabulaire de
   visibilité doit être traduit : YouTube refuse ``PUBLIC_TO_EVERYONE``.

2. L'upload YouTube doit recevoir les octets du média. Contrairement à TikTok
   (``PULL_FROM_URL``), YouTube ne référence aucune URL publique : dépendre
   d'une URL présignée expirante condamnait toute publication différée, cas
   fréquent en mode Excel.
"""

import asyncio
import io
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.excel_batch_service import parse_excel_file
from app.services.pipeline_publication_service import PipelinePublicationService
from app.services.social_publishing import (
    YouTubePublisher,
    social_publishing_manager,
)
from app.services.storage_service import storage_service


# ─── Helpers ──────────────────────────────────────────────────────────────────


def _build_xlsx(rows: list[list[str]]) -> bytes:
    """Construit un classeur minimal en mémoire pour ``parse_excel_file``."""
    openpyxl = pytest.importorskip("openpyxl")
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Campagne"
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


class _FakeQuery:
    """Requête factice renvoyant systématiquement ``None``."""

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def first(self):
        return None


class _FakeDb:
    """Session factice : aucune écriture réelle, mais trace des ajouts."""

    def __init__(self):
        self.added = []
        self.committed = False

    def query(self, *args, **kwargs):
        return _FakeQuery()

    def add(self, instance):
        self.added.append(instance)

    def commit(self):
        self.committed = True

    def refresh(self, instance):
        return instance

    def rollback(self):
        return None


def _make_video_version(video_url: str = "pipeline/batches/b1/r1/video.mp4"):
    return SimpleNamespace(
        id=1,
        uuid=None,
        project_id="proj-1",
        data=None,
        video_url=video_url,
    )


# ─── 1. Excel : la plateforme YouTube doit être conservée ─────────────────────


def test_excel_detection_conserve_la_plateforme_youtube():
    """En mode détection, « YouTube » ne doit pas être réécrit vers une autre cible."""
    payload = _build_xlsx([
        ["YouTube"],
        ["Message 1 : Notre démonstration complète en vidéo."],
    ])

    result = parse_excel_file(payload, "campagne.xlsx")

    assert result.valid_rows == 1, result.errors
    assert result.rows[0].plateforme == "YOUTUBE"


def test_excel_detection_youtube_insensible_a_la_casse():
    """La casse de la plateforme ne doit pas modifier la cible détectée."""
    payload = _build_xlsx([
        ["youtube"],
        ["Message 1 : Une présentation détaillée."],
    ])

    result = parse_excel_file(payload, "campagne.xlsx")

    assert result.valid_rows == 1, result.errors
    assert result.rows[0].plateforme == "YOUTUBE"


# ─── 2. Routage : YouTube passe par le publisher direct, jamais par Zernio ────


def test_youtube_excel_est_route_vers_le_publisher_direct():
    """Une ligne YouTube doit appeler le manager direct et effectuer l'appel réel."""

    async def run_test():
        row = SimpleNamespace(
            id="row-1",
            id_video="VIDEO-42",
            plateforme_cible="YouTube",
            caption="Une légende YouTube",
            script="Un script",
            user_id="user-1",
        )
        video_version = _make_video_version()
        db = _FakeDb()

        captured: dict = {}

        async def fake_publish_to_platforms(**kwargs):
            captured.update(kwargs)
            return [
                SimpleNamespace(
                    status="published",
                    post_id="YT123",
                    post_url="https://www.youtube.com/watch?v=YT123",
                    error_message=None,
                )
            ]

        with patch.object(
            social_publishing_manager,
            "publish_to_platforms",
            AsyncMock(side_effect=fake_publish_to_platforms),
        ):
            result = await PipelinePublicationService().publish_pipeline_row(
                pipeline_row=row,
                video_version=video_version,
                db=db,
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )

        assert result.provider == "youtube"
        assert result.external_call is True
        assert result.post_id == "YT123"
        assert captured["platforms"] == ["youtube"]

    asyncio.run(run_test())


def test_youtube_excel_recoit_une_visibilite_compatible_avec_lapi():
    """``PUBLIC_TO_EVERYONE`` est un vocabulaire TikTok, rejeté par YouTube."""

    async def run_test():
        row = SimpleNamespace(
            id="row-1",
            id_video="VIDEO-42",
            plateforme_cible="YouTube",
            caption="Une légende YouTube",
            script="Un script",
            user_id="user-1",
        )
        db = _FakeDb()
        captured: dict = {}

        async def fake_publish_to_platforms(**kwargs):
            captured.update(kwargs)
            return [
                SimpleNamespace(
                    status="published",
                    post_id="YT123",
                    post_url="https://www.youtube.com/watch?v=YT123",
                    error_message=None,
                )
            ]

        with patch.object(
            social_publishing_manager,
            "publish_to_platforms",
            AsyncMock(side_effect=fake_publish_to_platforms),
        ):
            await PipelinePublicationService().publish_pipeline_row(
                pipeline_row=row,
                video_version=_make_video_version(),
                db=db,
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )

        assert captured["post_data"]["privacy_level"] == "public"

    asyncio.run(run_test())


def test_tiktok_excel_conserve_le_vocabulaire_de_visibilite_tiktok():
    """La traduction YouTube ne doit jamais altérer la valeur attendue par TikTok."""
    assert (
        PipelinePublicationService._privacy_level_for("tiktok")
        == "PUBLIC_TO_EVERYONE"
    )
    assert PipelinePublicationService._privacy_level_for("youtube") == "public"
    assert (
        PipelinePublicationService._privacy_level_for("plateforme_inconnue")
        == "PUBLIC_TO_EVERYONE"
    )


# ─── 3. Traduction de la visibilité YouTube ───────────────────────────────────


@pytest.mark.parametrize(
    "requested, expected",
    [
        ("public", "public"),
        ("PUBLIC", "public"),
        ("PUBLIC_TO_EVERYONE", "public"),
        ("private", "private"),
        ("SELF_ONLY", "private"),
        ("unlisted", "unlisted"),
        ("UNLISTED", "unlisted"),
        (None, "public"),
        ("", "public"),
        ("valeur_inconnue", "public"),
    ],
)
def test_youtube_normalize_privacy_traduit_les_vocabulaires(requested, expected):
    assert YouTubePublisher._normalize_privacy(requested) == expected


# ─── 4. L'upload YouTube reçoit les octets, pas une URL expirante ─────────────


def test_youtube_upload_lit_les_octets_depuis_le_stockage():
    """Une URL présignée périmée ne doit plus pouvoir bloquer l'upload."""

    async def run_test():
        publisher = YouTubePublisher()
        connection = SimpleNamespace(user_id="user-1")
        video_version = _make_video_version()
        db = _FakeDb()
        captured: dict = {}

        async def fake_upload(**kwargs):
            captured.update(kwargs)
            return "VID123"

        with patch.object(
            publisher, "get_access_token", AsyncMock(return_value="TOKEN")
        ), patch.object(
            publisher, "_resumable_upload", AsyncMock(side_effect=fake_upload)
        ), patch.object(
            storage_service, "get_video_bytes", return_value=b"VIDEOBYTES"
        ), patch.object(
            storage_service, "get_verified_public_video_url", AsyncMock()
        ) as verified_url, patch(
            "app.services.social_publishing.requests.get"
        ) as http_get:
            post = await publisher.publish_video(
                connection,
                video_version,
                {"title": "Titre", "description": "Description"},
                db,
            )

        assert post.post_id == "VID123"
        assert post.post_url == "https://www.youtube.com/watch?v=VID123"
        assert captured["video_bytes"] == b"VIDEOBYTES"
        assert captured["video_size"] == len(b"VIDEOBYTES")
        # Aucun téléchargement HTTP : le média vient directement du stockage.
        assert http_get.call_count == 0
        assert verified_url.await_count == 0

    asyncio.run(run_test())


def test_youtube_upload_replie_sur_une_url_reparee_si_le_stockage_est_absent():
    """Le repli HTTP doit utiliser une URL vérifiée, jamais l'URL brute périmée."""

    async def run_test():
        publisher = YouTubePublisher()
        connection = SimpleNamespace(user_id="user-1")
        video_version = _make_video_version(
            "https://pub.example.r2.dev/bucket/bucket/pipeline/video.mp4"
        )
        db = _FakeDb()
        captured: dict = {}

        response = MagicMock()
        response.raise_for_status.return_value = None
        response.content = b"FALLBACKBYTES"

        async def fake_upload(**kwargs):
            captured.update(kwargs)
            return "VID999"

        with patch.object(
            publisher, "get_access_token", AsyncMock(return_value="TOKEN")
        ), patch.object(
            publisher, "_resumable_upload", AsyncMock(side_effect=fake_upload)
        ), patch.object(
            storage_service, "get_video_bytes", return_value=None
        ), patch.object(
            storage_service,
            "get_verified_public_video_url",
            AsyncMock(return_value="https://cdn.example.com/video.mp4"),
        ) as verified_url, patch(
            "app.services.social_publishing.requests.get", return_value=response
        ) as http_get:
            post = await publisher.publish_video(
                connection,
                video_version,
                {"title": "Titre", "description": "Description"},
                db,
            )

        assert post.post_id == "VID999"
        assert captured["video_bytes"] == b"FALLBACKBYTES"
        # L'URL transmise au téléchargement est celle réparée et vérifiée.
        assert http_get.call_args.args[0] == "https://cdn.example.com/video.mp4"
        assert verified_url.await_count == 1

    asyncio.run(run_test())


def test_youtube_upload_refuse_une_version_sans_media():
    """Une version vidéo sans données ni URL échoue explicitement."""

    async def run_test():
        publisher = YouTubePublisher()
        connection = SimpleNamespace(user_id="user-1")
        video_version = _make_video_version("")

        with patch.object(
            publisher, "get_access_token", AsyncMock(return_value="TOKEN")
        ):
            with pytest.raises(ValueError, match="URL"):
                await publisher.publish_video(
                    connection,
                    video_version,
                    {"title": "Titre", "description": "Description"},
                    _FakeDb(),
                )

    asyncio.run(run_test())


# ─── 5. Métadonnées et planification ─────────────────────────────────────────


def test_youtube_publication_planifiee_force_le_statut_prive():
    """YouTube exige ``privacyStatus=private`` avec ``publishAt``."""

    async def run_test():
        publisher = YouTubePublisher()
        connection = SimpleNamespace(user_id="user-1")
        captured: dict = {}

        async def fake_upload(**kwargs):
            captured.update(kwargs)
            return "VIDSCHED"

        from datetime import datetime, timedelta, timezone

        publish_at = datetime.now(timezone.utc) + timedelta(days=2)

        with patch.object(
            publisher, "get_access_token", AsyncMock(return_value="TOKEN")
        ), patch.object(
            publisher, "_resumable_upload", AsyncMock(side_effect=fake_upload)
        ), patch.object(
            storage_service, "get_video_bytes", return_value=b"BYTES"
        ):
            post = await publisher.publish_video(
                connection,
                _make_video_version(),
                {
                    "title": "Titre",
                    "description": "Description",
                    "scheduled_at": publish_at,
                },
                _FakeDb(),
            )

        status_body = captured["metadata"]["status"]
        assert status_body["privacyStatus"] == "private"
        assert status_body["publishAt"].endswith("Z")
        assert post.status == "scheduled"
        assert post.privacy_level == "private"

    asyncio.run(run_test())


def test_youtube_titre_tronque_a_la_limite_de_lapi():
    """Le titre envoyé à l'API YouTube ne doit jamais dépasser 100 caractères."""

    async def run_test():
        publisher = YouTubePublisher()
        connection = SimpleNamespace(user_id="user-1")
        captured: dict = {}

        async def fake_upload(**kwargs):
            captured.update(kwargs)
            return "VIDTITLE"

        with patch.object(
            publisher, "get_access_token", AsyncMock(return_value="TOKEN")
        ), patch.object(
            publisher, "_resumable_upload", AsyncMock(side_effect=fake_upload)
        ), patch.object(
            storage_service, "get_video_bytes", return_value=b"BYTES"
        ):
            await publisher.publish_video(
                connection,
                _make_video_version(),
                {"title": "T" * 250, "description": "Description"},
                _FakeDb(),
            )

        assert len(captured["metadata"]["snippet"]["title"]) == 100

    asyncio.run(run_test())
