"""Non-régression du circuit de publication Excel (Pipeline V2).

Ces tests verrouillent les deux exigences fonctionnelles suivantes :

1. Une ligne ``plateforme_cible='Facebook'`` doit réellement cibler Facebook,
   en mode Excel comme en mode manuel/étape-par-étape. Aucun détournement
   silencieux vers LinkedIn n'est acceptable.
2. L'upload Facebook doit viser une **Page**, jamais l'utilisateur qui a
   autorisé l'application : l'API Graph refuse ``POST /{user_id}/videos``.

Le circuit TikTok est également couvert ici pour garantir qu'il continue de
passer par Zernio et non par le publisher OAuth historique.
"""

import asyncio
import io
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.connectors.social.facebook_connector import FacebookConnector
from app.services.excel_batch_service import parse_excel_file
from app.services.oauth_service import FacebookOAuthProvider, oauth_manager
from app.services.pipeline_publication_service import PipelinePublicationService
from app.services.social_publishing import FacebookPublisher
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


class _StubProvider:
    """Provider OAuth minimal simulant une connexion Facebook réussie."""

    def __init__(self, page_id="PAGE_123", page_token="PAGE_TOKEN"):
        self._page_id = page_id
        self._page_token = page_token

    async def exchange_code_for_token(self, code, code_verifier):
        return {
            "access_token": "USER_TOKEN",
            "refresh_token": "USER_REFRESH",
            "expires_in": 3600,
        }

    async def get_user_info(self, access_token):
        return {"id": "USER_ID", "name": "Test User"}

    def resolve_account(self, access_token, user_info):
        if not self._page_id:
            return None
        return {"account_id": self._page_id, "access_token": self._page_token}


# ─── 1. Excel : la plateforme Facebook ne doit jamais devenir LinkedIn ────────


def test_excel_detection_conserve_la_plateforme_facebook():
    """En mode détection, « Facebook » ne doit pas être réécrit en LINKEDIN."""
    payload = _build_xlsx([
        ["Facebook"],
        ["Message 1 : Découvrez notre nouvelle solution."],
    ])

    result = parse_excel_file(payload, "campagne.xlsx")

    assert result.valid_rows == 1, result.errors
    assert result.rows[0].plateforme == "FACEBOOK"


def test_excel_detection_conserve_la_plateforme_tiktok():
    """Le circuit TikTok doit rester intact après la correction."""
    payload = _build_xlsx([
        ["TikTok"],
        ["Message 1 : Une astuce en 30 secondes."],
    ])

    result = parse_excel_file(payload, "campagne.xlsx")

    assert result.valid_rows == 1, result.errors
    assert result.rows[0].plateforme == "TIKTOK"


def test_excel_detection_signale_une_plateforme_insupportee():
    """Instagram ne doit pas être détourné vers une autre destination."""
    payload = _build_xlsx([
        ["Instagram"],
        ["Message 1 : Contenu non pris en charge."],
    ])

    result = parse_excel_file(payload, "campagne.xlsx")

    assert result.rows[0].plateforme == "INSTAGRAM"
    assert any("instagram" in warning.lower() for warning in result.warnings)


# ─── 2. Routage : Facebook via le publisher direct, TikTok via Zernio ─────────


def test_facebook_excel_est_route_vers_le_publisher_direct():
    """Facebook emprunte le manager OAuth, jamais Zernio."""
    row = SimpleNamespace(
        id_video="V1",
        plateforme_cible="Facebook",
        caption="Légende",
        script="Script",
        user_id="user-1",
    )
    video_version = SimpleNamespace(id=7, uuid="uuid-7", video_url="https://x/v.mp4")
    published = SimpleNamespace(status="published", post_id="p1", post_url="u1", error_message=None)

    with patch(
        "app.services.pipeline_publication_service.social_publishing_manager.publish_to_platforms",
        new=AsyncMock(return_value=[published]),
    ) as manager:
        result = asyncio.run(
            PipelinePublicationService().publish_pipeline_row(
                pipeline_row=row,
                video_version=video_version,
                db=_FakeDb(),
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )
        )

    assert manager.await_count == 1
    assert manager.await_args.kwargs["platforms"] == ["facebook"]
    assert result.provider == "facebook"
    assert result.external_call is True


def test_tiktok_excel_reste_route_vers_zernio():
    """TikTok ne doit jamais basculer sur le publisher OAuth historique."""
    assert PipelinePublicationService._provider_name("tiktok") == "tiktok_zernio"

    row = SimpleNamespace(
        id_video="V2",
        plateforme_cible="TikTok",
        caption="Légende",
        script="Script",
        user_id="user-1",
    )
    video_version = SimpleNamespace(id=8, uuid="uuid-8", video_url="https://x/v.mp4")

    with patch(
        "app.services.pipeline_publication_service.social_publishing_manager.publish_to_platforms",
        new=AsyncMock(),
    ) as manager, patch.object(
        PipelinePublicationService,
        "_publish_zernio_tiktok",
        new=AsyncMock(
            return_value=SimpleNamespace(
                provider="tiktok_zernio",
                mode="REAL_ALLOWED",
                external_call=True,
                status="processing",
                post_id="tt-1",
                post_url=None,
                social_post=None,
            )
        ),
    ) as zernio:
        asyncio.run(
            PipelinePublicationService().publish_pipeline_row(
                pipeline_row=row,
                video_version=video_version,
                db=_FakeDb(),
                publication_mode="REAL_ALLOWED",
                real_publication_confirmed=True,
            )
        )

    assert zernio.await_count == 1
    assert manager.await_count == 0


# ─── 3. Découverte des Pages Facebook ─────────────────────────────────────────


def test_fetch_pages_retourne_les_pages_administrees():
    """``/me/accounts`` doit alimenter la liste des Pages exploitables."""
    connector = FacebookConnector()

    class _Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "data": [
                    {"id": "PAGE_A", "name": "Page A", "access_token": "TOKEN_A"},
                    {"id": "PAGE_B", "name": "Page B", "access_token": "TOKEN_B"},
                ]
            }

    with patch(
        "app.connectors.social.facebook_connector.requests.get",
        return_value=_Response(),
    ) as http_get:
        pages = connector.fetch_pages("USER_TOKEN")

    assert [page["id"] for page in pages] == ["PAGE_A", "PAGE_B"]
    assert http_get.call_args.args[0].endswith("/me/accounts")


def test_resolve_account_retourne_lidentifiant_de_page_pas_lutilisateur():
    """La connexion doit mémoriser la Page, jamais l'utilisateur."""
    provider = FacebookOAuthProvider()

    with patch.object(
        FacebookConnector,
        "fetch_pages",
        return_value=[{"id": "PAGE_42", "name": "Page 42", "access_token": "PAGE_TOKEN"}],
    ):
        resolved = provider.resolve_account("USER_TOKEN", {"id": "USER_7"})

    assert resolved == {"account_id": "PAGE_42", "access_token": "PAGE_TOKEN"}


def test_resolve_account_sans_page_retourne_none():
    """Sans Page administrable, aucun identifiant utilisateur ne doit être retenu."""
    provider = FacebookOAuthProvider()

    with patch.object(FacebookConnector, "fetch_pages", return_value=[]):
        assert provider.resolve_account("USER_TOKEN", {"id": "USER_7"}) is None


def test_oauth_callback_facebook_persiste_la_page_et_son_token():
    """Le callback doit enregistrer l'ID de Page et le Page access token."""
    db = _FakeDb()

    with patch.object(
        oauth_manager, "get_provider", return_value=_StubProvider()
    ), patch.object(
        oauth_manager, "encrypt_token", side_effect=lambda value: f"enc:{value}"
    ):
        connection = asyncio.run(
            oauth_manager.handle_oauth_callback(
                provider_name="facebook",
                code="code",
                state="state",
                code_verifier="verifier",
                user_id="user-1",
                db=db,
            )
        )

    assert connection.provider_account_id == "PAGE_123"
    assert connection.access_token_cipher == "enc:PAGE_TOKEN"
    assert connection.connection_status == "CONNECTED"


def test_oauth_callback_facebook_sans_page_retombe_sur_lutilisateur():
    """Sans Page, la connexion reste créée : l'erreur est explicite à la publication."""
    db = _FakeDb()

    with patch.object(
        oauth_manager, "get_provider", return_value=_StubProvider(page_id=None)
    ), patch.object(
        oauth_manager, "encrypt_token", side_effect=lambda value: f"enc:{value}"
    ):
        connection = asyncio.run(
            oauth_manager.handle_oauth_callback(
                provider_name="facebook",
                code="code",
                state="state",
                code_verifier="verifier",
                user_id="user-1",
                db=db,
            )
        )

    assert connection.provider_account_id == "USER_ID"


# ─── 4. Upload Facebook : Page cible et URL réparée ───────────────────────────


def test_facebook_upload_utilise_la_page_resolue_et_non_lutilisateur():
    """``page_id`` transmis au connecteur doit être la Page, pas l'utilisateur."""
    publisher = FacebookPublisher()
    connection = SimpleNamespace(
        user_id="user-1",
        provider_account_id="USER_ID",
        access_token_cipher="cipher",
        refresh_token_cipher=None,
        token_expires_at=None,
        connection_status="CONNECTED",
    )
    video_version = SimpleNamespace(
        id=5, project_id="proj-1", data=b"video", video_url=None
    )

    with patch.object(
        publisher, "get_access_token", new=AsyncMock(return_value="USER_TOKEN")
    ), patch.object(
        publisher.connector,
        "resolve_page",
        new=AsyncMock(return_value=("PAGE_99", "PAGE_TOKEN")),
    ), patch.object(
        publisher, "_run_upload", new=AsyncMock(
            return_value={"platform_post_id": "post-1"}
        )
    ) as upload, patch.object(
        publisher, "_store_page_token"
    ) as store_token:
        post = asyncio.run(
            publisher.publish_video(connection, video_version, {"title": "T"}, _FakeDb())
        )

    assert upload.await_args.args[1] == "PAGE_99"
    assert upload.await_args.args[2] == "PAGE_TOKEN"
    store_token.assert_called_once()
    assert post.status == "published"


def test_facebook_upload_refuse_une_cible_sans_page():
    """Sans Page résolvable, mieux vaut échouer que publier au mauvais endroit."""
    publisher = FacebookPublisher()
    connection = SimpleNamespace(
        user_id="user-1",
        provider_account_id="",
        access_token_cipher="cipher",
        refresh_token_cipher=None,
        token_expires_at=None,
        connection_status="CONNECTED",
    )
    video_version = SimpleNamespace(id=5, project_id="p", data=b"v", video_url=None)

    with patch.object(
        publisher, "get_access_token", new=AsyncMock(return_value="USER_TOKEN")
    ), patch.object(
        publisher.connector,
        "resolve_page",
        new=AsyncMock(return_value=(None, None)),
    ), patch.object(publisher, "_run_upload", new=AsyncMock()) as upload:
        with pytest.raises(ValueError, match="Aucune Page Facebook"):
            asyncio.run(
                publisher.publish_video(connection, video_version, {}, _FakeDb())
            )

    assert upload.await_count == 0


def test_facebook_telecharge_lurl_reparente_par_le_stockage():
    """L'URL enregistrée doit être réparée avant tout téléchargement."""
    publisher = FacebookPublisher()
    broken = "https://pub-x.r2.dev/camerflow-videos/pipeline/b1/video.mp4"
    repaired = "https://pub-x.r2.dev/pipeline/b1/video.mp4"
    video_version = SimpleNamespace(id=5, data=None, video_url=broken)

    with patch.object(
        storage_service,
        "get_verified_public_video_url",
        new=AsyncMock(return_value=repaired),
    ) as resolve, patch.object(
        publisher, "_download_video", new=AsyncMock(return_value=b"bytes")
    ) as download:
        data = asyncio.run(publisher._get_video_data(video_version))

    assert data == b"bytes"
    assert resolve.await_args.args[0] == broken
    assert download.await_args.args[0] == repaired


def test_facebook_resolve_page_prefere_la_page_enregistree():
    """Une Page déjà connue doit être réutilisée sans ambiguïté."""
    publisher = FacebookPublisher()
    connection = SimpleNamespace(provider_account_id="PAGE_B")

    with patch.object(
        publisher.connector,
        "resolve_page",
        new=AsyncMock(return_value=("PAGE_B", "TOKEN_B")),
    ) as resolve:
        page_id, token = asyncio.run(
            publisher._resolve_page(connection, "USER_TOKEN")
        )

    assert resolve.await_args.kwargs["preferred_page_id"] == "PAGE_B"
    assert (page_id, token) == ("PAGE_B", "TOKEN_B")
