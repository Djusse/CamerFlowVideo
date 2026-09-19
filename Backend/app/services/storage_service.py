import asyncio
import hashlib
import io
import ipaddress
import logging
import os
import urllib.parse
from typing import Optional

import httpx
from minio import Minio
from app.core.minio_client import (
    MINIO_BUCKET,
    MINIO_PUBLIC_READ,
    get_presigned_url,
    get_public_url,
    minio_client,
)
from app.core.db import get_db
from app.crud.stored_file import save_file, get_file, delete_file


logger = logging.getLogger(__name__)

# Répertoire de cache local des objets écrits par l'application. Le stockage
# distant (Cloudflare R2) peut être momentanément indisponible ; conserver une
# copie locale permet aux étapes suivantes (extraction de termes, composition
# vidéo) de relire immédiatement un objet qui vient d'être produit, sans
# dépendre du réseau.
LOCAL_OBJECT_CACHE_DIR = os.getenv(
    "LOCAL_OBJECT_CACHE_DIR",
    os.path.join("uploads", ".object-cache"),
)


def _local_cache_path(object_name: str) -> Optional[str]:
    """Retourne le chemin de cache local associé à une clé d'objet.

    Le nom de fichier est dérivé d'un condensat de la clé afin d'éviter toute
    traversée de répertoire (``..``), les caractères exotiques et les accents
    présents dans certaines clés d'upload.
    """
    if not object_name:
        return None
    digest = hashlib.sha256(object_name.encode("utf-8")).hexdigest()
    return os.path.join(LOCAL_OBJECT_CACHE_DIR, digest[:2], digest)


def _read_local_cache(object_name: str) -> Optional[bytes]:
    """Lit la copie locale d'un objet si elle existe."""
    path = _local_cache_path(object_name)
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        logger.debug(
            "Lecture du cache local impossible pour %s",
            object_name,
            exc_info=True,
        )
        return None


def _write_local_cache(object_name: str, data: bytes) -> None:
    """Enregistre une copie locale d'un objet, sans jamais lever d'exception."""
    path = _local_cache_path(object_name)
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)
    except OSError:
        logger.debug(
            "Écriture du cache local impossible pour %s",
            object_name,
            exc_info=True,
        )


def _is_public_https_url(value: Optional[str]) -> bool:
    """Vérifie qu'une URL est un endpoint HTTPS publiquement adressable."""
    if not value:
        return False

    try:
        parsed = urllib.parse.urlparse(str(value).strip())
        hostname = parsed.hostname
        if parsed.scheme.lower() != "https" or not hostname:
            return False
        if parsed.username or parsed.password:
            return False

        normalized_host = hostname.rstrip(".").lower()
        if normalized_host in {"localhost", "localhost.localdomain"}:
            return False
        if normalized_host.endswith((".localhost", ".local", ".internal")):
            return False

        try:
            address = ipaddress.ip_address(normalized_host)
        except ValueError:
            return True

        return not (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_unspecified
        )
    except ValueError:
        return False


def _extract_storage_object_name(value: Optional[str], bucket_name: str) -> Optional[str]:
    """Extrait une clé de stockage depuis une clé brute ou une URL locale."""
    if not value:
        return None

    candidate = str(value).strip()
    if not candidate or "://" not in candidate:
        return candidate or None

    try:
        parsed = urllib.parse.urlparse(candidate)
    except ValueError:
        return None

    query_object_name = urllib.parse.parse_qs(parsed.query).get("object_name")
    if query_object_name and query_object_name[0]:
        return urllib.parse.unquote(query_object_name[0])

    path = urllib.parse.unquote(parsed.path).lstrip("/")

    # Certaines URLs historiques ont été produites avec un endpoint public déjà
    # mappé sur le bucket, puis complétées par ce même bucket : la clé de l'objet
    # commence alors par ``<bucket>/``. On retire le premier segment s'il
    # correspond au bucket, sans rejeter une clé légitime qui le contiendrait
    # plus profondément.
    segments = [segment for segment in path.split("/") if segment]
    if segments and segments[0] == str(bucket_name or "").strip():
        segments = segments[1:]

    if parsed.scheme.lower() not in {"http", "https"}:
        return None
    return "/".join(segments) or None


class PublicVideoURLUnavailable(ValueError):
    """L'objet vidéo ne possède pas d'URL HTTPS publique exploitable."""


class StorageService:
    # Attributs de classe conservés pour les tests et les intégrations qui
    # injectent le client ou le bucket avant l'instanciation. ``None`` signifie
    # que la configuration module courante doit être utilisée.
    client = None
    bucket_name = None

    # Le préflight HTTPS reste informatif : une microcoupure réseau ne doit pas
    # faire échouer une publication dont la vidéo est bel et bien en ligne.
    _PREFLIGHT_ATTEMPTS = 3
    _PREFLIGHT_BACKOFF_SECONDS = 1.5

    def __init__(self):
        configured_client = type(self).client
        if configured_client is not None:
            # Injection explicite au niveau de la classe : le client fourni est
            # déjà prêt à l'emploi.
            self.client = configured_client
        else:
            # En production ``minio_client`` est une instance Minio. Certains
            # adaptateurs de test l'exposent toutefois comme une fabrique.
            configured_module_client = minio_client
            self.client = (
                configured_module_client()
                if callable(configured_module_client)
                else configured_module_client
            )
        self.bucket_name = type(self).bucket_name or MINIO_BUCKET

    def put_object(self, object_name: str, data: bytes, content_type: str = "application/octet-stream") -> bool:
        """Enregistre un objet dans MinIO, avec repli sur MySQL en cas d'échec

        Une copie locale est systématiquement écrite au préalable : les étapes
        suivantes du pipeline peuvent ainsi relire l'objet sans dépendre de la
        disponibilité du stockage distant.
        """
        _write_local_cache(object_name, data)
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
            
            self.client.put_object(
                self.bucket_name,
                object_name,
                data=io.BytesIO(data),
                length=len(data),
                content_type=content_type
            )
            return True
        except Exception as e:
            logger.warning(
                "Erreur de stockage MinIO pour %s : %s. Basculement vers MySQL...",
                object_name,
                e,
            )
            try:
                db = next(get_db())
                save_file(db, object_name, data, content_type)
                return True
            except Exception as db_e:
                logger.error("Erreur sauvegarde MySQL pour %s : %s", object_name, db_e)
                # Le cache local contient déjà l'objet : le pipeline peut
                # poursuivre même si MinIO et MySQL sont indisponibles.
                return _read_local_cache(object_name) is not None

    def get_object_url(self, object_name: str, expires_in_hours: int = 24) -> Optional[str]:
        """Génère une URL présignée ou une URL interne si le fichier est dans MySQL"""
        # Vérifions d'abord en base de données au cas où il a été stocké par le fallback
        try:
            db = next(get_db())
            if get_file(db, object_name):
                host = os.getenv("API_URL", "http://localhost:8000")
                safe_name = urllib.parse.quote(object_name)
                return f"{host}/files/download?object_name={safe_name}"
        except Exception as e:
            print(f"Erreur vérification MySQL: {e}")

        # Sinon on présume qu'il est sur MinIO
        try:
            return get_presigned_url(self.bucket_name, object_name, expires_in_hours * 3600)
        except Exception as e:
            print(f"Erreur lors de l'obtention de l'URL présignée MinIO : {e}")
            return None

    def _get_public_video_url_for_object(
        self,
        object_name: str,
        expires_in_hours: int = 24,
    ) -> str:
        """Construit une URL publique à partir d'une clé réellement stockée."""
        # Une URL historique peut désigner la capture du lot et non le média :
        # lorsque la clé se termine par le dossier de rendu, le fichier attendu
        # est ``video.mp4``. Sans ce complément, la publication échoue sur un
        # objet inexistant alors que la vidéo est bien présente.
        normalized_key = (object_name or "").strip("/")
        if normalized_key and not normalized_key.lower().endswith(".mp4"):
            normalized_key = f"{normalized_key}/video.mp4"
        object_name = normalized_key

        # Le fallback MySQL est servi par CamerFlow. Il doit disposer d'une
        # adresse HTTPS publique distincte de l'API locale de développement.
        try:
            db = next(get_db())
            if get_file(db, object_name):
                public_api_url = (
                    os.getenv("PUBLIC_API_URL")
                    or os.getenv("CAMERFLOW_PUBLIC_URL")
                    or ""
                ).strip().rstrip("/")
                if not _is_public_https_url(public_api_url):
                    raise PublicVideoURLUnavailable(
                        "PUBLIC_API_URL ou CAMERFLOW_PUBLIC_URL doit être une URL HTTPS publique "
                        "pour publier une vidéo stockée dans MySQL"
                    )
                safe_name = urllib.parse.quote(object_name, safe="")
                return f"{public_api_url}/files/download?object_name={safe_name}"
        except PublicVideoURLUnavailable:
            raise
        except Exception as exc:
            logger.warning("Erreur vérification MySQL pour URL publique: %s", exc)

        # Pour R2 configuré en lecture publique, utiliser directement le domaine
        # public (par exemple ``*.r2.dev``). Une URL présignée calculée avec ce
        # domaine peut être invalide car R2 signe normalement via son endpoint
        # S3/API, pas via le domaine public de lecture.
        if MINIO_PUBLIC_READ:
            try:
                public_url = get_public_url(self.bucket_name, object_name)
            except Exception as exc:
                raise PublicVideoURLUnavailable(
                    f"Impossible de construire l'URL publique du stockage: {exc}"
                ) from exc
            if not _is_public_https_url(public_url):
                raise PublicVideoURLUnavailable(
                    "MINIO_PUBLIC_ENDPOINT doit être une URL HTTPS publique "
                    "lorsque MINIO_PUBLIC_READ=true"
                )
            return public_url

        # Sinon, demander une URL présignée à MinIO. Même si MinIO renvoie une
        # chaîne valide, son endpoint peut encore être interne : on la vérifie
        # avant de la transmettre à Zernio.
        try:
            presigned_url = get_presigned_url(
                self.bucket_name,
                object_name,
                expires_in_hours * 3600,
            )
        except Exception as exc:
            raise PublicVideoURLUnavailable(
                f"Impossible de générer une URL vidéo publique MinIO: {exc}"
            ) from exc

        if not _is_public_https_url(presigned_url):
            raise PublicVideoURLUnavailable(
                "MinIO doit fournir une URL présignée HTTPS publiquement accessible "
                "via MINIO_EXTERNAL_ENDPOINT"
            )
        return presigned_url

    def get_public_video_url(
        self,
        video_reference: str,
        expires_in_hours: int = 24,
    ) -> str:
        """Retourne une URL HTTPS publiquement téléchargeable pour un provider externe.

        Cette méthode reste synchrone et conserve la compatibilité des flux
        existants. La vérification que l'objet répond effectivement est réalisée
        par ``get_verified_public_video_url`` dans les flux qui en ont besoin.
        """
        candidate = (video_reference or "").strip()
        if _is_public_https_url(candidate):
            return candidate

        object_name = _extract_storage_object_name(candidate, self.bucket_name)
        if not object_name:
            raise PublicVideoURLUnavailable(
                "La vidéo ne possède ni URL HTTPS publique ni référence de stockage exploitable"
            )
        return self._get_public_video_url_for_object(object_name, expires_in_hours)

    @staticmethod
    def _safe_url_for_log(value: str) -> str:
        """Retire les paramètres potentiellement sensibles d'une URL de log."""
        try:
            parsed = urllib.parse.urlsplit(value)
            return urllib.parse.urlunsplit(
                (parsed.scheme, parsed.netloc, parsed.path, "", "")
            )
        except ValueError:
            return "<url-invalide>"

    async def verify_public_video_url(
        self,
        video_url: str,
        *,
        timeout_seconds: float = 20.0,
    ) -> None:
        """Vérifie que l'URL vidéo est téléchargeable depuis Internet.

        Le test utilise un GET en streaming avec un Range minimal : il vérifie
        l'accès réel de la ressource sans télécharger toute la vidéo. Les codes
        200 et 206 sont acceptés, contrairement à une simple validation de forme
        HTTPS qui laisserait passer une URL retournant 404.
        """
        if not _is_public_https_url(video_url):
            raise PublicVideoURLUnavailable(
                "L'URL vidéo destinée à Zernio doit être HTTPS et publiquement accessible"
            )

        safe_url = self._safe_url_for_log(video_url)
        logger.info("Préflight vidéo TikTok: vérification de %s", safe_url)
        try:
            async with httpx.AsyncClient(
                follow_redirects=True,
                timeout=timeout_seconds,
            ) as client:
                async with client.stream(
                    "GET",
                    video_url,
                    headers={"Range": "bytes=0-0"},
                ) as response:
                    if response.status_code not in {200, 206}:
                        raise PublicVideoURLUnavailable(
                            f"L'URL vidéo retourne HTTP {response.status_code}"
                        )

                    content_type = (
                        response.headers.get("content-type") or ""
                    ).split(";", 1)[0].strip().lower()
                    if content_type.startswith("text/html"):
                        raise PublicVideoURLUnavailable(
                            "L'URL vidéo retourne une page HTML au lieu d'un fichier vidéo"
                        )

                    has_bytes = False
                    async for chunk in response.aiter_bytes(chunk_size=64 * 1024):
                        if chunk:
                            has_bytes = True
                            break
                    if not has_bytes:
                        raise PublicVideoURLUnavailable(
                            "L'URL vidéo est accessible mais ne retourne aucun contenu"
                        )

                    logger.info(
                        "Préflight vidéo TikTok réussi: url=%s status=%s content_type=%s",
                        safe_url,
                        response.status_code,
                        content_type or "inconnu",
                    )
        except PublicVideoURLUnavailable:
            logger.warning("Préflight vidéo TikTok refusé: url=%s", safe_url)
            raise
        except httpx.HTTPError as exc:
            # Une simple fluctuation réseau ne doit pas condamner la
            # publication : le préflight est informatif, pas un verrou. Deux
            # tentatives supplémentaires absorbent les microcoupures. Le nom de
            # classe est journalisé car ``str()`` d'un timeout est souvent vide.
            reason = str(exc) or type(exc).__name__
            last_error: Exception = exc
            for attempt in range(1, self._PREFLIGHT_ATTEMPTS):
                await asyncio.sleep(self._PREFLIGHT_BACKOFF_SECONDS * attempt)
                try:
                    async with httpx.AsyncClient(
                        follow_redirects=True,
                        timeout=timeout_seconds,
                    ) as client:
                        async with client.stream(
                            "GET",
                            video_url,
                            headers={"Range": "bytes=0-0"},
                        ) as response:
                            if response.status_code in {200, 206}:
                                content_type = (
                                    response.headers.get("content-type") or ""
                                ).split(";", 1)[0].strip().lower()
                                if not content_type.startswith("text/html"):
                                    logger.info(
                                        "Préflight vidéo TikTok rétabli après %d tentative(s): url=%s",
                                        attempt,
                                        safe_url,
                                    )
                                    return
                                last_error = PublicVideoURLUnavailable(
                                    "L'URL vidéo retourne une page HTML au lieu "
                                    "d'un fichier vidéo"
                                )
                            else:
                                last_error = PublicVideoURLUnavailable(
                                    f"L'URL vidéo retourne HTTP {response.status_code}"
                                )
                except httpx.HTTPError as retry_exc:
                    last_error = retry_exc

            logger.warning(
                "Préflight vidéo TikTok impossible: url=%s erreur=%s",
                safe_url,
                reason,
            )
            raise PublicVideoURLUnavailable(
                f"Impossible de télécharger la vidéo depuis l'URL publique ({reason})"
            ) from last_error

    async def get_verified_public_video_url(
        self,
        video_reference: str,
        expires_in_hours: int = 24,
    ) -> str:
        """Résout puis vérifie l'URL réellement utilisable par un provider externe.

        Si une ancienne URL HTTPS est périmée, la référence de stockage est
        réévaluée afin de tenter le fallback MySQL ou l'URL MinIO/R2 courante.
        """
        candidate = self.get_public_video_url(video_reference, expires_in_hours)
        try:
            await self.verify_public_video_url(candidate)
            return candidate
        except PublicVideoURLUnavailable as first_error:
            object_name = _extract_storage_object_name(
                (video_reference or "").strip(),
                self.bucket_name,
            )
            if not object_name:
                raise

            try:
                fallback = self._get_public_video_url_for_object(
                    object_name,
                    expires_in_hours,
                )
            except PublicVideoURLUnavailable:
                raise first_error

            if fallback == candidate:
                raise first_error

            try:
                await self.verify_public_video_url(fallback)
                logger.info(
                    "URL vidéo historique remplacée par la source de stockage: object=%s",
                    object_name,
                )
                return fallback
            except PublicVideoURLUnavailable as fallback_error:
                raise PublicVideoURLUnavailable(
                    "La vidéo n'est accessible ni via l'URL enregistrée ni via la "
                    f"source de stockage ({fallback_error})"
                ) from fallback_error

    def get_object_bytes(self, object_name: str) -> Optional[bytes]:
        """Lit les bytes d'un objet depuis le cache local, MySQL ou MinIO.

        L'ordre est volontaire : le cache local et MySQL répondent en quelques
        millisecondes, alors qu'une lecture MinIO/R2 peut bloquer plusieurs
        dizaines de secondes lorsque le réseau est instable. Tous les objets
        écrits par ``put_object`` disposent d'une copie locale.
        """
        # 1. Cache local (aucun appel réseau)
        cached = _read_local_cache(object_name)
        if cached is not None:
            return cached

        # 2. MySQL (repli historique côté base)
        try:
            db = next(get_db())
            stored = get_file(db, object_name)
            if stored and stored.data:
                return bytes(stored.data)
        except Exception as e:
            logger.warning("get_object_bytes : erreur MySQL pour %s : %s", object_name, e)

        # 3. MinIO/R2 en dernier recours. Deux tentatives suffisent : le client
        # est configuré avec des timeouts bornés (voir minio_client), une panne
        # réseau franche échoue donc vite et un simple aléa dispose d'une reprise.
        last_error: Optional[Exception] = None
        for attempt in range(2):
            try:
                response = self.client.get_object(self.bucket_name, object_name)
                try:
                    data = response.read()
                finally:
                    response.close()
                    response.release_conn()
                _write_local_cache(object_name, data)
                return data
            except Exception as e:
                last_error = e
                logger.warning(
                    "get_object_bytes : erreur MinIO pour %s (tentative %d/2) : %s",
                    object_name,
                    attempt + 1,
                    e,
                )
        logger.error(
            "get_object_bytes : objet introuvable dans le stockage distant : %s (%s)",
            object_name,
            last_error,
        )
        return None

    def get_video_bytes(self, video_reference: str) -> Optional[bytes]:
        """Résout une référence vidéo en objet puis lit ses octets localement.

        Cette méthode est destinée aux validations techniques qui doivent
        inspecter le fichier réel avant un envoi à un provider externe. Elle ne
        tente pas de télécharger une URL publique : le préflight HTTPS reste la
        responsabilité de ``get_verified_public_video_url``.
        """
        object_name = _extract_storage_object_name(video_reference, self.bucket_name)
        if not object_name:
            candidate = (video_reference or "").strip()
            if candidate.lower().startswith("internal://"):
                object_name = candidate[len("internal://"):].lstrip("/")
        if not object_name:
            return None
        return self.get_object_bytes(object_name)

    def delete_object(self, object_name: str) -> bool:
        """Supprime un objet de MinIO et de MySQL"""
        success = False
        try:
            self.client.remove_object(self.bucket_name, object_name)
            success = True
        except Exception as e:
            print(f"Erreur suppression MinIO: {e}")
            
        try:
            db = next(get_db())
            if delete_file(db, object_name):
                success = True
        except Exception as e:
            print(f"Erreur suppression MySQL: {e}")
            
        return success

storage_service = StorageService()
