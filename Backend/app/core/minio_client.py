"""
Configuration MinIO S3-compatible.
Initialise deux clients : interne et externe pour les URLs.
Gère les variables d'environnement, parsing d'URLs et sécurité.
Fournit des URLs présignées pour l'accès aux fichiers.
"""

import os
from minio import Minio
from urllib.parse import urlparse

# Lire les variables d'environnement
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin123")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false").lower() == "true"
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "videos")
MINIO_REGION = os.getenv("MINIO_REGION", "us-east-1")

# Parser l'endpoint pour extraire le host (sans protocole).
# Évite le cas urlparse("localhost:9000") qui interprète "localhost" comme un schéma.
if "://" in MINIO_ENDPOINT:
    parsed_url = urlparse(MINIO_ENDPOINT)
    endpoint_host = parsed_url.netloc
    if parsed_url.scheme == "https":
        MINIO_SECURE = True
else:
    endpoint_host = MINIO_ENDPOINT

minio_client = Minio(
    endpoint_host,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=MINIO_SECURE,
    region=MINIO_REGION
)

# Endpoint externe pour les URLs générées (ex: localhost:9000 au lieu de minio:9000)
MINIO_EXTERNAL_ENDPOINT = os.getenv("MINIO_EXTERNAL_ENDPOINT", MINIO_ENDPOINT)
if "://" in MINIO_EXTERNAL_ENDPOINT:
    parsed_ext = urlparse(MINIO_EXTERNAL_ENDPOINT)
    ext_host = parsed_ext.netloc
    ext_secure = parsed_ext.scheme == "https"
else:
    ext_host = MINIO_EXTERNAL_ENDPOINT
    ext_secure = MINIO_SECURE

minio_client_external = Minio(
    ext_host,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=ext_secure,
    region=MINIO_REGION
)

def get_presigned_url(bucket_name: str, object_name: str, expires_seconds: int = 3600) -> str:
    """
    Génère une URL pré-signée (temporaire) pour accéder à un objet MinIO

    Args:
        bucket_name: Nom du bucket
        object_name: Nom de l'objet/fichier
        expires_seconds: Durée de validité de l'URL en secondes (défaut: 1 heure)

    Returns:
        URL pré-signée pour accéder au fichier
    """
    from datetime import timedelta
    url = minio_client_external.presigned_get_object(
        bucket_name,
        object_name,
        expires=timedelta(seconds=expires_seconds)
    )
    return url

def get_public_url(bucket_name: str, object_name: str) -> str:
    """
    Génère une URL publique pour accéder à un objet MinIO
    (Nécessite que le bucket soit configuré en mode public)

    Args:
        bucket_name: Nom du bucket
        object_name: Nom de l'objet/fichier

    Returns:
        URL publique pour accéder au fichier
    """
    protocol = "https" if ext_secure else "http"
    return f"{protocol}://{ext_host}/{bucket_name}/{object_name}"
