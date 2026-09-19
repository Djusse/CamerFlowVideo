"""
Configuration MinIO/S3-compatible pour MinIO local et Cloudflare R2.

Le stockage distingue trois usages :
- ``MINIO_ENDPOINT`` : endpoint S3 utilisé pour écrire les objets ;
- ``MINIO_EXTERNAL_ENDPOINT`` : endpoint externe historique utilisé pour les
  URLs présignées MinIO ;
- ``MINIO_PUBLIC_ENDPOINT`` : endpoint de lecture publique, notamment le
  domaine ``r2.dev`` de Cloudflare R2.

Pour R2, ``MINIO_PUBLIC_READ=true`` permet de transmettre une URL publique
 directe à Zernio. Cela évite de signer une URL avec un domaine ``r2.dev`` qui
 n'est pas l'endpoint S3 de signature.
"""

import os
from datetime import timedelta
from urllib.parse import urlparse

import urllib3
from dotenv import load_dotenv
from minio import Minio
from urllib3.util.retry import Retry

# ``minio_client`` est importé tôt par plusieurs modules. Charger explicitement
# le .env racine ici garantit que la configuration R2 est disponible avant la
# construction des clients, quel que soit le point d'entrée du backend.
_ENV_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env"))
load_dotenv(_ENV_FILE, override=False)


def _endpoint_parts(value: str, default_secure: bool = False) -> tuple[str, bool]:
    """Retourne ``(host, secure)`` pour un endpoint avec ou sans protocole."""
    if "://" in value:
        parsed = urlparse(value)
        if not parsed.netloc:
            raise ValueError(f"Endpoint de stockage invalide : {value!r}")
        return parsed.netloc, parsed.scheme.lower() == "https"
    return value, default_secure


# Le client urllib3 utilisé par défaut par MinIO applique ``read=300 s`` avec
# ``total=5`` tentatives. Un stockage distant momentanément injoignable (R2,
# réseau instable) bloquait donc la requête plusieurs minutes avant que le
# repli local ne soit tenté. Ces valeurs bornées garantissent qu'une lecture
# échoue vite, afin que le repli MySQL/cache local prenne le relais
# immédiatement.
MINIO_CONNECT_TIMEOUT = float(os.getenv("MINIO_CONNECT_TIMEOUT", "10"))
MINIO_READ_TIMEOUT = float(os.getenv("MINIO_READ_TIMEOUT", "30"))
MINIO_MAX_RETRIES = int(os.getenv("MINIO_MAX_RETRIES", "2"))


def _build_http_client() -> urllib3.PoolManager:
    """Construit un pool HTTP à timeouts bornés pour MinIO/R2.

    Retourne une connexion qui échoue rapidement plutôt que de retenir un
    worker (et, dans un contexte FastAPI, la boucle d'événements) pendant
    plusieurs minutes lorsque le stockage distant est indisponible.
    """
    return urllib3.PoolManager(
        timeout=urllib3.Timeout(
            connect=MINIO_CONNECT_TIMEOUT,
            read=MINIO_READ_TIMEOUT,
        ),
        maxsize=10,
        retries=Retry(
            total=MINIO_MAX_RETRIES,
            backoff_factor=0.3,
            status_forcelist=[500, 502, 503, 504],
        ),
    )


# Variables d'environnement. MINIO_BUCKET_NAME reste accepté comme alias de
# migration, mais MINIO_BUCKET est le nom canonique utilisé par l'application.
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin123")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false").lower() == "true"
MINIO_BUCKET = os.getenv("MINIO_BUCKET") or os.getenv("MINIO_BUCKET_NAME", "videos")
MINIO_REGION = os.getenv("MINIO_REGION", "us-east-1")

endpoint_host, endpoint_secure = _endpoint_parts(MINIO_ENDPOINT, MINIO_SECURE)
MINIO_SECURE = MINIO_SECURE or endpoint_secure

minio_client = Minio(
    endpoint_host,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=MINIO_SECURE,
    region=MINIO_REGION,
    http_client=_build_http_client(),
)

# Endpoint externe historique pour les URLs présignées MinIO.
MINIO_EXTERNAL_ENDPOINT = os.getenv("MINIO_EXTERNAL_ENDPOINT", MINIO_ENDPOINT)
ext_host, ext_secure = _endpoint_parts(MINIO_EXTERNAL_ENDPOINT, MINIO_SECURE)

minio_client_external = Minio(
    ext_host,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=ext_secure,
    region=MINIO_REGION,
    http_client=_build_http_client(),
)


def _is_public_read_only_host(host: str) -> bool:
    """Indique si l'hôte est un domaine public de lecture R2 (``*.r2.dev``).

    Ces domaines exposent un bucket en lecture seule : ils ne participent pas à
    la signature S3 et répondent HTTP 404 à une URL présignée. Les utiliser pour
    signer produit donc une URL inutilisable, avec en prime un chemin de bucket
    dupliqué puisque le domaine est déjà mappé sur le bucket.
    """
    normalized = (host or "").strip().lower().split(":", 1)[0].rstrip(".")
    return normalized.endswith(".r2.dev")


# Le client réellement utilisé pour signer. Un endpoint public de lecture ne
# sait pas signer : dans ce cas la signature est calculée par l'endpoint S3
# canonique (``MINIO_ENDPOINT``), dont l'hôte est adressable par les providers
# externes chez Cloudflare R2.
presign_client = (
    minio_client
    if _is_public_read_only_host(ext_host)
    else minio_client_external
)

def _normalize_public_endpoint(value: str) -> str:
    """Retire un segment de bucket éventuellement recopié dans l'endpoint.

    Un endpoint mal configuré du type ``https://pub-xxx.r2.dev/camerflow-videos``
    produisait des URLs contenant le bucket deux fois. Comme le domaine public
    R2 est déjà mappé sur le bucket, le chemin attendu est la clé de l'objet.
    """
    raw = (value or "").strip()
    if "://" not in raw:
        return raw

    parsed = urlparse(raw)
    segments = [segment for segment in parsed.path.split("/") if segment]
    if segments and segments[0].strip().lower() == MINIO_BUCKET.strip().lower():
        segments = segments[1:]

    return f"{parsed.scheme}://{parsed.netloc}" + (
        "/" + "/".join(segments) if segments else ""
    )


# Endpoint public de lecture. Par défaut, on réutilise l'endpoint externe pour
# préserver le comportement MinIO existant.
MINIO_PUBLIC_ENDPOINT = _normalize_public_endpoint(
    os.getenv("MINIO_PUBLIC_ENDPOINT", MINIO_EXTERNAL_ENDPOINT)
)
public_host, public_secure = _endpoint_parts(MINIO_PUBLIC_ENDPOINT, ext_secure)
MINIO_PUBLIC_READ = os.getenv("MINIO_PUBLIC_READ", "false").lower() == "true"

# ``bucket`` est le chemin standard de MinIO. Les URLs publiques R2 ``r2.dev``
# associent généralement déjà le domaine à un bucket et attendent seulement la
# clé de l'objet.
MINIO_PUBLIC_URL_STYLE = os.getenv("MINIO_PUBLIC_URL_STYLE", "auto").lower()


def get_presigned_url(bucket_name: str, object_name: str, expires_seconds: int = 3600) -> str:
    """Génère une URL présignée temporaire pour un objet MinIO/S3.

    La signature est toujours calculée par l'endpoint S3 (``presign_client``).
    Signer via un domaine public de lecture ``*.r2.dev`` produisait une URL
    rejetée en HTTP 404, car seule l'API S3 sait valider une signature.
    """
    return presign_client.presigned_get_object(
        bucket_name,
        object_name,
        expires=timedelta(seconds=expires_seconds),
    )


def get_public_url(bucket_name: str, object_name: str) -> str:
    """Construit l'URL HTTPS d'un objet servi publiquement."""
    protocol = "https" if public_secure else "http"
    base_url = f"{protocol}://{public_host.rstrip('/') }"
    style = MINIO_PUBLIC_URL_STYLE
    if style == "auto":
        style = "object" if public_host.lower().endswith(".r2.dev") else "bucket"
    path = object_name if style == "object" else f"{bucket_name}/{object_name}"
    return f"{base_url}/{path.lstrip('/')}"
