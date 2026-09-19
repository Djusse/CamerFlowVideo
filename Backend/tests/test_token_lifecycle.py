"""Non-régression du cycle de vie des jetons OAuth.

Deux règles métier sont verrouillées ici :

1. **Une connexion ne doit jamais être condamnée pour une panne transitoire.**
   L'access token Google et TikTok ne vit qu'une heure, alors que le refresh
   token reste valable plusieurs mois. Le marquage ``EXPIRED`` était appliqué à
   la moindre exception (coupure réseau, 5xx) ; or ce statut retire la connexion
   du filtre de publication, imposant une reconnexion manuelle injustifiée.

2. **Une connexion ``EXPIRED`` doit rester publiable.** C'est précisément le
   cas normal en mode Excel : la vidéo est rendue puis la publication survient
   des heures plus tard, bien après l'expiration du jeton d'accès. La connexion
   doit donc être sélectionnée, le publisher renouvelant le jeton avant l'appel.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.oauth_service import OAuthManager
from app.services.social_publishing import (
    AccessTokenRejected,
    SocialPublisher,
    YouTubePublisher,
)


# ─── Helpers ──────────────────────────────────────────────────────────────────


class _FakeQuery:
    """Requête factice renvoyant la connexion fournie."""

    def __init__(self, connection):
        self._connection = connection

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self._connection

    def all(self):
        return [self._connection] if self._connection else []


class _FakeDb:
    """Session factice traçant les validations et les insertions."""

    def __init__(self, connection=None):
        self._connection = connection
        self.commits = 0
        self.added = []

    def query(self, *args, **kwargs):
        return _FakeQuery(self._connection)

    def add(self, instance):
        self.added.append(instance)

    def commit(self):
        self.commits += 1

    def refresh(self, instance):
        return instance

    def rollback(self):
        return None


class _ExpiredError(Exception):
    """Erreur imitant une réponse OAuth refusée (porte un status_code)."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.response = SimpleNamespace(status_code=status_code)


def _make_connection(
    status="CONNECTED",
    expires_in_minutes=60,
    refresh_token="refresh-cipher",
):
    return SimpleNamespace(
        id="conn-1",
        user_id="user-1",
        provider_name="youtube",
        provider_account_id="channel-1",
        access_token_cipher="access-cipher",
        refresh_token_cipher=refresh_token,
        token_expires_at=datetime.now(timezone.utc)
        + timedelta(minutes=expires_in_minutes),
        connection_status=status,
    )


def _patch_oauth(decrypted="plain-token", encrypted="enc:new"):
    """Neutralise le chiffrement : ces tests portent sur la logique, pas sur Fernet."""
    return (
        patch(
            "app.services.social_publishing.oauth_manager.decrypt_token",
            return_value=decrypted,
        ),
        patch(
            "app.services.social_publishing.oauth_manager.encrypt_token",
            return_value=encrypted,
        ),
    )


# ─── 1. Sélection des connexions publiable ────────────────────────────────────


def test_connexion_expiree_reste_selectionnable_pour_publication():
    """Une connexion EXPIRED doit rester publiable : le jeton sera renouvelé."""
    manager = OAuthManager()
    connection = _make_connection(status="EXPIRED")

    with patch.object(manager, "get_user_connections", return_value=[connection]):
        selected = manager.get_publishable_connection("user-1", "youtube")

    assert selected is connection


def test_connexion_revoquee_est_ecartee():
    """REVOKED impose une reconnexion : inutile de tenter un renouvellement."""
    manager = OAuthManager()
    connection = _make_connection(status="REVOKED")

    with patch.object(manager, "get_user_connections", return_value=[connection]):
        selected = manager.get_publishable_connection("user-1", "youtube")

    assert selected is None


def test_connexion_en_echec_definitif_est_ecartee():
    """FAILED signale une authentification techniquement irrécupérable."""
    manager = OAuthManager()
    connection = _make_connection(status="FAILED")

    with patch.object(manager, "get_user_connections", return_value=[connection]):
        assert manager.get_publishable_connection("user-1", "youtube") is None


def test_connexion_connectee_est_selectionnee():
    """Le cas nominal reste inchangé."""
    manager = OAuthManager()
    connection = _make_connection(status="CONNECTED")

    with patch.object(manager, "get_user_connections", return_value=[connection]):
        assert (
            manager.get_publishable_connection("user-1", "youtube") is connection
        )


# ─── 2. Rafraîchissement automatique du jeton ─────────────────────────────────


def test_jeton_expire_est_renouvele_automatiquement():
    """Un access token expiré doit être régénéré, sans reconnexion utilisateur."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=-5)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock(
        return_value={"access_token": "fresh", "expires_in": 3600}
    )

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ):
        token = asyncio.run(publisher.get_access_token(connection, db))

    assert token == "fresh"
    assert connection.access_token_cipher == "enc:new"
    assert connection.connection_status == "CONNECTED"
    assert db.commits == 1


def test_jeton_valide_nest_pas_renouvele():
    """Un jeton confortablement valide ne doit générer aucun appel réseau."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=60)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock()

    decrypt_patch, encrypt_patch = _patch_oauth(decrypted="current-access")
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ):
        token = asyncio.run(publisher.get_access_token(connection, db))

    assert token == "current-access"
    provider.refresh_token.assert_not_called()


def test_marge_de_securite_anticipe_le_renouvellement():
    """Un jeton expirant dans moins de 10 min est renouvelé par anticipation."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=3)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock(
        return_value={"access_token": "early", "expires_in": 3600}
    )

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ):
        token = asyncio.run(publisher.get_access_token(connection, db))

    assert token == "early"
    provider.refresh_token.assert_called_once()


def test_force_refresh_ignore_lecheance_annoncee():
    """Un 401 prouve que le jeton est refusé même si sa date semble valide."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=45)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock(
        return_value={"access_token": "forced", "expires_in": 3600}
    )

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ):
        token = asyncio.run(
            publisher.get_access_token(connection, db, force_refresh=True)
        )

    assert token == "forced"
    provider.refresh_token.assert_called_once()


# ─── 3. Un échec transitoire ne doit pas condamner la connexion ───────────────


def test_echec_reseau_du_refresh_ne_marque_pas_expired():
    """Une coupure réseau ne doit pas retirer la connexion du circuit."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=-5)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock(
        side_effect=ConnectionError("Network is unreachable")
    )

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ):
        with pytest.raises(Exception, match="rafraîchissement échoué"):
            asyncio.run(publisher.get_access_token(connection, db))

    assert connection.connection_status == "CONNECTED"
    assert db.commits == 0


def test_erreur_serveur_du_refresh_ne_marque_pas_expired():
    """Un 500 côté fournisseur est transitoire : la connexion reste valide."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=-5)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock(
        side_effect=_ExpiredError("Server Error", status_code=500)
    )

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ):
        with pytest.raises(Exception, match="rafraîchissement échoué"):
            asyncio.run(publisher.get_access_token(connection, db))

    assert connection.connection_status == "CONNECTED"


def test_revocation_reelle_marque_expired():
    """``invalid_grant`` signifie que l'utilisateur a retiré l'accès."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=-5)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock(
        side_effect=_ExpiredError("invalid_grant: Token has been revoked")
    )

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ):
        with pytest.raises(Exception, match="rafraîchissement échoué"):
            asyncio.run(publisher.get_access_token(connection, db))

    assert connection.connection_status == "EXPIRED"
    assert db.commits == 1


def test_absence_de_refresh_token_explique_la_reconnexion():
    """Sans refresh token, aucun renouvellement n'est possible : message clair."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=-5, refresh_token=None)
    db = _FakeDb()

    decrypt_patch, _ = _patch_oauth()
    with decrypt_patch:
        with pytest.raises(Exception, match="sans refresh token"):
            asyncio.run(publisher.get_access_token(connection, db))


# ─── 4. Upload YouTube : renouvellement avant et pendant le transfert ─────────


def _make_video_version():
    return SimpleNamespace(id=1, uuid=None, project_id="p-1", data=b"video", video_url="k/v.mp4")


def test_upload_renouvelle_le_jeton_avant_transfert():
    """Le jeton est régénéré juste avant l'upload : un long transfert ne peut
    pas démarrer avec un jeton sur le point d'expirer."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=30)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock(
        return_value={"access_token": "upload-token", "expires_in": 3600}
    )

    captured = {}

    async def fake_upload(access_token, metadata, video_bytes, video_size):
        captured["token"] = access_token
        return "VIDEO_ID"

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ), patch.object(publisher, "_resumable_upload", side_effect=fake_upload):
        post = asyncio.run(
            publisher.publish_video(
                connection,
                _make_video_version(),
                {"title": "T", "description": "D"},
                db,
            )
        )

    assert captured["token"] == "upload-token"
    assert post.post_id == "VIDEO_ID"


def test_jeton_refuse_pendant_upload_declenche_un_nouvel_essai():
    """Un 401 en cours d'upload ne doit pas échouer : nouvel essai après refresh.

    ``publish_video`` renouvelle le jeton *avant* d'engager l'upload (marge de
    sécurité), puis une seconde fois si la plateforme rejette ce jeton. Le
    provider factice renvoie donc deux jetons distincts afin de prouver que le
    nouvel essai utilise bien un jeton fraîchement obtenu.
    """
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=30)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock(
        side_effect=[
            {"access_token": "upload-token", "expires_in": 3600},
            {"access_token": "retry-token", "expires_in": 3600},
        ]
    )

    attempts = []

    async def flaky_upload(access_token, metadata, video_bytes, video_size):
        attempts.append(access_token)
        if len(attempts) == 1:
            raise AccessTokenRejected("YouTube: token d'accès invalide ou expiré")
        return "VIDEO_RETRY"

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ), patch.object(publisher, "_resumable_upload", side_effect=flaky_upload):
        post = asyncio.run(
            publisher.publish_video(
                connection,
                _make_video_version(),
                {"title": "T", "description": "D"},
                db,
            )
        )

    assert attempts == ["upload-token", "retry-token"]
    assert post.post_id == "VIDEO_RETRY"


def test_quota_depasse_ne_declenche_pas_de_nouvel_essai():
    """Une erreur métier (quota) doit remonter telle quelle, sans refresh."""
    publisher = YouTubePublisher()
    connection = _make_connection(expires_in_minutes=30)
    db = _FakeDb()

    provider = MagicMock()
    provider.refresh_token = AsyncMock()

    async def quota_upload(access_token, metadata, video_bytes, video_size):
        raise Exception("YouTube: quota journalier dépassé")

    decrypt_patch, encrypt_patch = _patch_oauth()
    with decrypt_patch, encrypt_patch, patch(
        "app.services.social_publishing.oauth_manager.get_provider",
        return_value=provider,
    ), patch.object(publisher, "_resumable_upload", side_effect=quota_upload):
        with pytest.raises(Exception, match="quota journalier"):
            asyncio.run(
                publisher.publish_video(
                    connection,
                    _make_video_version(),
                    {"title": "T", "description": "D"},
                    db,
                )
            )

    # Un seul renouvellement (celui précédant l'upload), pas de retry.
    assert provider.refresh_token.call_count == 1


# ─── 5. Classification des erreurs de refresh ─────────────────────────────────


@pytest.mark.parametrize(
    "message, expected",
    [
        ("invalid_grant", True),
        ("invalid_client", True),
        ("unauthorized_client", True),
        ("Token has been expired or revoked", True),
        ("access_denied", True),
        ("Connection reset by peer", False),
        ("Read timed out", False),
        ("503 Service Unavailable", False),
    ],
)
def test_classification_des_erreurs_de_refresh(message, expected):
    """Seules les révocations définitives doivent condamner la connexion."""
    assert SocialPublisher._is_permanent_refresh_error(Exception(message)) is expected


def test_status_401_sur_refresh_est_permanent():
    """Un 401 explicite du fournisseur signale un refresh token invalide."""
    error = _ExpiredError("Unauthorized", status_code=401)
    assert SocialPublisher._is_permanent_refresh_error(error) is True


def test_status_429_sur_refresh_reste_transitoire():
    """Un quota de rafraîchissement (429) ne doit pas condamner la connexion."""
    error = _ExpiredError("Too Many Requests", status_code=429)
    assert SocialPublisher._is_permanent_refresh_error(error) is False
