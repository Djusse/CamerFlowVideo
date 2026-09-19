"""Client HTTP asynchrone pour la publication TikTok via Zernio.

La clé API est lue uniquement depuis la configuration backend. Ce module ne doit
jamais être importé par le frontend et ne contient aucun mode de simulation local :
le choix SIMULATION/REAL_ALLOWED est appliqué par le service Pipeline avant tout
appel à ce client.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional
from urllib.parse import urljoin

import httpx

from app.core.config import settings


class ZernioConfigurationError(RuntimeError):
    """Configuration backend insuffisante pour appeler Zernio."""


class ZernioAPIError(RuntimeError):
    """Erreur normalisée renvoyée par l'API Zernio."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        payload: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


@dataclass(frozen=True)
class ZernioPostResult:
    """Réponse normalisée de création ou de suivi d'un post Zernio."""

    post_id: Optional[str]
    status: str
    post_url: Optional[str]
    raw: dict[str, Any]
    published_at: Optional[str] = None
    error: Optional[str] = None


class ZernioClient:
    """Accès minimal et typé aux endpoints Zernio nécessaires à CamerFlow."""

    TIKTOK_PUBLIC_PRIVACY = "PUBLIC_TO_EVERYONE"
    TIKTOK_MEDIA_TYPE = "video"
    SUCCESS_CREATE_STATUS_CODES = frozenset({200, 201, 202, 207})

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.ZERNIO_API_KEY
        configured_base_url = base_url or settings.ZERNIO_BASE_URL
        self.base_url = configured_base_url.rstrip("/") + "/"
        self.timeout_seconds = timeout_seconds or settings.ZERNIO_TIMEOUT_SECONDS

    @property
    def is_configured(self) -> bool:
        """Indique si la clé API est présente sans révéler sa valeur."""
        return bool(self.api_key and self.base_url)

    def _require_configuration(self) -> None:
        if not self.api_key:
            raise ZernioConfigurationError(
                "Zernio n'est pas configuré : ZERNIO_API_KEY est absent"
            )
        if not self.base_url:
            raise ZernioConfigurationError(
                "Zernio n'est pas configuré : ZERNIO_BASE_URL est absent"
            )

    def _url(self, path: str) -> str:
        return urljoin(self.base_url, path.lstrip("/"))

    async def get_tiktok_connect_url(
        self,
        *,
        profile_id: str,
        redirect_uri: Optional[str] = None,
    ) -> str:
        """Demande à Zernio l'URL OAuth hébergée pour TikTok.

        ``GET /v1/connect/tiktok`` est un endpoint API authentifié : il ne
        doit pas être ouvert directement dans le navigateur. Zernio retourne
        une propriété ``authUrl`` que le navigateur peut ensuite ouvrir.
        """
        if not profile_id or not profile_id.strip():
            raise ValueError("profile_id Zernio obligatoire")

        params: dict[str, str] = {"profileId": profile_id.strip()}
        if redirect_uri and redirect_uri.strip():
            params["redirect_url"] = redirect_uri.strip()

        _, response_payload = await self._request(
            "GET",
            "connect/tiktok",
            params=params,
        )
        if not isinstance(response_payload, Mapping):
            raise ZernioAPIError(
                "Réponse de connexion TikTok Zernio invalide",
                payload=response_payload,
            )

        auth_url = response_payload.get("authUrl")
        if not isinstance(auth_url, str) or not auth_url.strip():
            raise ZernioAPIError(
                "Zernio n'a pas retourné authUrl pour la connexion TikTok",
                payload=dict(response_payload),
            )
        return auth_url.strip()

    @staticmethod
    def _json_or_text(response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return response.text

    @classmethod
    def _extract_error_message(cls, payload: Any) -> Optional[str]:
        """Extrait un message utile des différentes réponses d'erreur Zernio."""
        if isinstance(payload, Mapping):
            for key in (
                "errorMessage",
                "message",
                "detail",
                "reason",
                "failureReason",
                "error",
                "errors",
            ):
                value = payload.get(key)
                if value in (None, "", [], {}):
                    continue
                message = cls._extract_error_message(value)
                if message:
                    return message
            return None

        if isinstance(payload, list):
            messages = [
                message
                for item in payload
                if (message := cls._extract_error_message(item))
            ]
            return "; ".join(messages) if messages else None

        if isinstance(payload, str) and payload.strip():
            return payload.strip()
        return None

    @classmethod
    def _error_message(cls, payload: Any, status_code: int) -> str:
        return cls._extract_error_message(payload) or f"Erreur Zernio HTTP {status_code}"

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Mapping[str, Any]] = None,
        payload: Optional[Mapping[str, Any]] = None,
    ) -> tuple[int, Any]:
        self._require_configuration()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.request(
                    method,
                    self._url(path),
                    headers=headers,
                    params=params,
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ZernioAPIError(
                "Le délai d'attente Zernio est dépassé ; aucun renvoi automatique "
                "n'a été déclenché pour éviter un doublon",
            ) from exc
        except httpx.HTTPError as exc:
            raise ZernioAPIError(f"Connexion Zernio impossible : {exc}") from exc

        response_payload = self._json_or_text(response)
        if response.status_code >= 400:
            raise ZernioAPIError(
                self._error_message(response_payload, response.status_code),
                status_code=response.status_code,
                payload=response_payload,
            )
        return response.status_code, response_payload

    async def get_tiktok_creator_info(
        self,
        *,
        account_id: str,
        media_type: str = TIKTOK_MEDIA_TYPE,
    ) -> dict[str, Any]:
        """Récupère les capacités TikTok du compte Zernio connecté."""
        if not account_id:
            raise ValueError("account_id Zernio obligatoire pour creator-info")
        _, payload = await self._request(
            "GET",
            f"accounts/{account_id}/tiktok/creator-info",
            params={"mediaType": media_type},
        )
        if not isinstance(payload, dict):
            raise ZernioAPIError("Réponse creator-info Zernio invalide", payload=payload)
        return payload

    @classmethod
    def validate_public_tiktok_capabilities(
        cls,
        creator_info: Mapping[str, Any],
    ) -> None:
        """Refuse une publication publique si TikTok ne l'autorise pas."""
        allowed_values = creator_info.get("privacy_level_options")
        if allowed_values is None:
            allowed_values = creator_info.get("privacyLevelOptions")
        if allowed_values is None:
            allowed_values = creator_info.get("privacy_levels")

        if isinstance(allowed_values, list):
            normalized = {
                str(item.get("value") if isinstance(item, Mapping) else item)
                for item in allowed_values
            }
            if cls.TIKTOK_PUBLIC_PRIVACY not in normalized:
                raise ZernioAPIError(
                    "Le compte TikTok Zernio n'autorise pas la visibilité publique"
                )

        # Certaines réponses signalent directement une restriction de compte.
        if creator_info.get("can_post") is False or creator_info.get("canPost") is False:
            raise ZernioAPIError(
                "Le compte TikTok Zernio n'est pas autorisé à publier"
            )

    @classmethod
    def build_tiktok_post_payload(
        cls,
        *,
        account_id: str,
        video_url: str,
        caption: str,
        title: Optional[str] = None,
        dry_run: bool = False,
        publish_now: bool = True,
        is_aigc: Optional[bool] = None,
    ) -> dict[str, Any]:
        """Construit le payload TikTok public documenté par Zernio."""
        if not account_id:
            raise ValueError("account_id Zernio obligatoire pour publier sur TikTok")
        if not video_url or not video_url.lower().startswith("https://"):
            raise ValueError(
                "Zernio exige une URL vidéo HTTPS directement téléchargeable"
            )

        tiktok_settings: dict[str, Any] = {
            "privacyLevel": cls.TIKTOK_PUBLIC_PRIVACY,
            "allowComment": True,
            "allowDuet": True,
            "allowStitch": True,
            "contentPreviewConfirmed": True,
            "expressConsentGiven": True,
            "mediaType": cls.TIKTOK_MEDIA_TYPE,
        }
        if is_aigc is not None:
            tiktok_settings["videoMadeWithAi"] = bool(is_aigc)

        # Zernio attend des objets pour les cibles de publication et les médias.
        # Les anciennes clés ``platforms: ["tiktok"]`` et ``mediaUrls`` sont
        # acceptées par les tests historiques mais rejetées par l'API actuelle
        # avec « expected object, received string ».
        payload: dict[str, Any] = {
            "title": title or "Vidéo générée par CamerFlow",
            "content": caption or "",
            "mediaItems": [
                {
                    "type": "video",
                    "url": video_url,
                    "mimeType": "video/mp4",
                }
            ],
            "platforms": [
                {
                    "platform": "tiktok",
                    "accountId": account_id,
                    "platformSpecificData": tiktok_settings,
                }
            ],
            "publishNow": publish_now,
            "dryRun": dry_run,
        }
        return payload

    async def dry_run_post(
        self,
        *,
        account_id: str,
        video_url: str,
        caption: str,
        title: Optional[str] = None,
        is_aigc: Optional[bool] = None,
    ) -> dict[str, Any]:
        """Valide le post auprès de Zernio sans le publier."""
        payload = self.build_tiktok_post_payload(
            account_id=account_id,
            video_url=video_url,
            caption=caption,
            title=title,
            dry_run=True,
            publish_now=False,
            is_aigc=is_aigc,
        )
        _, response_payload = await self._request("POST", "posts", payload=payload)
        if not isinstance(response_payload, dict):
            raise ZernioAPIError(
                "Réponse dryRun Zernio invalide",
                payload=response_payload,
            )
        return response_payload

    async def create_tiktok_post(
        self,
        *,
        account_id: str,
        video_url: str,
        caption: str,
        title: Optional[str] = None,
        is_aigc: Optional[bool] = None,
    ) -> ZernioPostResult:
        """Crée une publication TikTok publique via Zernio."""
        payload = self.build_tiktok_post_payload(
            account_id=account_id,
            video_url=video_url,
            caption=caption,
            title=title,
            dry_run=False,
            publish_now=True,
            is_aigc=is_aigc,
        )
        status_code, response_payload = await self._request(
            "POST",
            "posts",
            payload=payload,
        )
        if status_code not in self.SUCCESS_CREATE_STATUS_CODES:
            raise ZernioAPIError(
                f"Création du post TikTok Zernio non confirmée (HTTP {status_code})",
                status_code=status_code,
                payload=response_payload,
            )
        if not isinstance(response_payload, dict):
            raise ZernioAPIError(
                "Réponse de création Zernio invalide",
                status_code=status_code,
                payload=response_payload,
            )

        post = self._normalize_post_result(response_payload)
        if status_code == 207 and post.status in {"failed", "error"}:
            detail = f": {post.error}" if post.error else "."
            raise ZernioAPIError(
                "Zernio a créé la requête mais TikTok a refusé la publication"
                + detail,
                status_code=status_code,
                payload=response_payload,
            )
        return post

    async def get_post_status(self, *, post_id: str) -> ZernioPostResult:
        """Récupère l'état courant d'un post Zernio.

        Zernio expose le post créé par ``POST /posts`` via
        ``GET /posts/{postId}``. La réponse est enveloppée dans ``post`` et
        contient l'état propre à chaque plateforme, notamment
        ``platformPostUrl`` pour le lien public TikTok.
        """
        if not post_id or not post_id.strip():
            raise ValueError("post_id Zernio obligatoire pour consulter le statut")

        _, response_payload = await self._request(
            "GET",
            f"posts/{post_id.strip()}",
        )
        if not isinstance(response_payload, Mapping):
            raise ZernioAPIError(
                "Réponse de statut Zernio invalide",
                payload=response_payload,
            )
        return self._normalize_post_result(response_payload)

    @staticmethod
    def _normalize_post_result(payload: Mapping[str, Any]) -> ZernioPostResult:
        """Normalise les réponses de création et de consultation Zernio."""
        post_payload: Mapping[str, Any] = payload
        nested_post = payload.get("post")
        if isinstance(nested_post, Mapping):
            post_payload = nested_post

        post_id = (
            post_payload.get("id")
            or post_payload.get("_id")
            or post_payload.get("postId")
            or post_payload.get("post_id")
        )
        status = str(post_payload.get("status") or "processing").lower()
        post_url = (
            post_payload.get("url")
            or post_payload.get("postUrl")
            or post_payload.get("post_url")
            or post_payload.get("tiktokUrl")
        )

        published_at = post_payload.get("publishedAt") or post_payload.get("published_at")
        error = ZernioClient._extract_error_message(post_payload)

        platforms = post_payload.get("platforms")
        if isinstance(platforms, list):
            tiktok_target = next(
                (
                    item for item in platforms
                    if isinstance(item, Mapping)
                    and str(item.get("platform") or "").lower() == "tiktok"
                ),
                None,
            )
            if isinstance(tiktok_target, Mapping):
                target_status = tiktok_target.get("status")
                if target_status:
                    status = str(target_status).lower()
                post_url = (
                    tiktok_target.get("platformPostUrl")
                    or tiktok_target.get("postUrl")
                    or tiktok_target.get("platform_post_url")
                    or post_url
                )
                post_id = (
                    post_id
                    or tiktok_target.get("platformPostId")
                    or tiktok_target.get("postId")
                )
                published_at = (
                    tiktok_target.get("publishedAt")
                    or tiktok_target.get("published_at")
                    or published_at
                )
                target_error = ZernioClient._extract_error_message(tiktok_target)
                if target_error:
                    error = target_error
                if status in {"failed", "error"}:
                    post_url = None

        return ZernioPostResult(
            post_id=str(post_id) if post_id is not None else None,
            status=status,
            post_url=str(post_url) if post_url else None,
            raw=dict(payload),
            published_at=str(published_at) if published_at else None,
            error=str(error) if error else None,
        )


zernio_client = ZernioClient()
