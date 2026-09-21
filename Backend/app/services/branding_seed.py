"""
Seed idempotent du branding par défaut.

Garantit qu'AUCUNE valeur par défaut n'est perdue :
- restaure les champs vides (None / chaîne vide) depuis `branding_defaults` ;
- crée les deux logos par défaut (fond clair / fond sombre) si la galerie est vide,
  avec la variante pour fond sombre comme logo actif ;
- garantit un fond noir et un texte blanc.

La fonction est idempotente : elle ne duplique jamais un logo déjà présent et
n'écrase jamais un choix explicite de l'utilisateur.
"""

import io
import json as _json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

# Enregistre TOUS les modèles SQLAlchemy (dont VideoSettings) afin que les
# relations déclarées par nom de chaîne (ex. User.video_settings) puissent être
# résolues. Sans cet import, `configure_mappers()` échoue et le seed des valeurs
# par défaut reste silencieusement inopérant.
import app.models  # noqa: F401

from app.core.branding_defaults import (
    BACKGROUND_ASSETS_DIR,
    BACKGROUND_FORMATS,
    BRANDING_ASSETS_DIR,
    DEFAULT_BACKGROUND_FILES,
    DEFAULT_BACKGROUND_KEY,
    DEFAULT_BRANDING,
    DEFAULT_LOGO_FILES,
    DEFAULT_LOGO_KEY,
)
from app.core.minio_client import (
    MINIO_BUCKET,
    MINIO_PUBLIC_READ,
    get_public_url,
    minio_client,
)

logger = logging.getLogger(__name__)

# Libellés lisibles pour la galerie
DEFAULT_LOGO_LABELS = {
    "blanc": "Logo par défaut (fond clair)",
    "noir": "Logo alternatif (fond sombre)",
}
DEFAULT_BACKGROUND_LABELS = {
    "fond1": "Fond par défaut 1",
    "fond2": "Fond 2",
}


def _upload_default_background(user_id: str, key: str, filename: str) -> Optional[dict]:
    """Téléverse un JPEG de fond par défaut sur MinIO."""
    path = os.path.join(BACKGROUND_ASSETS_DIR, filename)
    if not os.path.isfile(path):
        logger.warning(f"[BrandingSeed] Fichier de fond introuvable : {path}")
        return None

    with open(path, "rb") as fh:
        raw = fh.read()

    background_id = str(uuid.uuid4())
    object_name = f"branding/{user_id}/backgrounds/{background_id}.jpeg"
    minio_client.put_object(
        MINIO_BUCKET,
        object_name,
        io.BytesIO(raw),
        length=len(raw),
        content_type="image/jpeg",
    )
    return {
        "id": background_id,
        "url": _build_logo_url(object_name),
        "name": DEFAULT_BACKGROUND_LABELS.get(key, filename),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "system_key": key,
    }


def _is_default_background(entry: dict, key: str, filename: str) -> bool:
    name = str(entry.get("name") or "").strip().lower()
    url = str(entry.get("url") or "").lower()
    system_key = str(entry.get("system_key") or "").strip().lower()
    return (
        system_key == key
        or name == DEFAULT_BACKGROUND_LABELS.get(key, "").lower()
        or filename.lower() in url
    )


def _build_logo_url(object_name: str) -> str:
    """Construit l'URL publique d'un logo."""
    if MINIO_PUBLIC_READ:
        return get_public_url(MINIO_BUCKET, object_name)

    minio_endpoint = os.getenv("MINIO_EXTERNAL_ENDPOINT") or os.getenv(
        "MINIO_ENDPOINT", "localhost:9000"
    )
    minio_endpoint = minio_endpoint.rstrip("/")
    if not minio_endpoint.startswith(("http://", "https://")):
        secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
        minio_endpoint = f"{'https' if secure else 'http'}://{minio_endpoint}"
    return f"{minio_endpoint}/{MINIO_BUCKET}/{object_name}"


def _ensure_public_logo_policy() -> None:
    """Rend les logos lisibles sans authentification (nécessaire pour le rendu vidéo)."""
    public_policy = _json.dumps({
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": {"AWS": ["*"]},
            "Action": ["s3:GetObject"],
            "Resource": [f"arn:aws:s3:::{MINIO_BUCKET}/branding/*"],
        }],
    })
    try:
        minio_client.set_bucket_policy(MINIO_BUCKET, public_policy)
    except Exception as policy_err:  # pragma: no cover - dépend de MinIO
        logger.warning(f"[BrandingSeed] Échec de l'application de la politique publique : {policy_err}")


def _upload_default_logo(user_id: str, key: str, filename: str) -> Optional[dict]:
    """Téléverse un PNG par défaut sur MinIO et retourne son entrée de galerie."""
    path = os.path.join(BRANDING_ASSETS_DIR, filename)
    if not os.path.isfile(path):
        logger.warning(f"[BrandingSeed] Fichier logo introuvable : {path}")
        return None

    with open(path, "rb") as fh:
        raw = fh.read()

    logo_id = str(uuid.uuid4())
    object_name = f"branding/{user_id}/{logo_id}.png"
    minio_client.put_object(
        MINIO_BUCKET,
        object_name,
        io.BytesIO(raw),
        length=len(raw),
        content_type="image/png",
    )
    return {
        "id": logo_id,
        "url": _build_logo_url(object_name),
        "name": DEFAULT_LOGO_LABELS.get(key, filename),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "system_key": key,
    }


def restore_default_fields(branding) -> bool:
    """
    Recopie les champs vides (None / chaîne vide) depuis la source unique.

    Ne touche jamais à une valeur déjà renseignée : aucun choix explicite de
    l'utilisateur n'est écrasé. Retourne True si au moins un champ a été restauré.
    """
    changed = False
    for field, default in DEFAULT_BRANDING.items():
        current = getattr(branding, field, None)
        if current is None or (isinstance(current, str) and not current.strip()):
            setattr(branding, field, default)
            changed = True
    return changed


def _is_default_logo(entry: dict, key: str, filename: str) -> bool:
    """Reconnaît un logo livré par l'application dans une galerie existante."""
    name = str(entry.get("name") or "").strip().lower()
    url = str(entry.get("url") or "").lower()
    system_key = str(entry.get("system_key") or "").strip().lower()
    return (
        system_key == key
        or name == DEFAULT_LOGO_LABELS.get(key, "").lower()
        or filename.lower() in url
    )


def ensure_default_branding(db: Session, branding) -> None:
    """
    Applique la restauration des défauts et garantit les deux logos système.

    Les anciennes galeries peuvent déjà contenir un logo utilisateur ou un seul
    logo système : on complète alors la galerie sans remplacer les choix existants.
    """
    changed = restore_default_fields(branding)
    logos = [entry for entry in (branding.logos or []) if isinstance(entry, dict)]
    had_existing_logos = bool(logos)
    existing_default_keys = {
        key
        for key, filename in DEFAULT_LOGO_FILES.items()
        if any(_is_default_logo(entry, key, filename) for entry in logos)
    }

    missing_defaults = [
        (key, filename)
        for key, filename in DEFAULT_LOGO_FILES.items()
        if key not in existing_default_keys
    ]
    if missing_defaults:
        _ensure_public_logo_policy()
        for key, filename in missing_defaults:
            try:
                entry = _upload_default_logo(branding.user_id, key, filename)
            except Exception as upload_err:  # pragma: no cover - dépend de MinIO
                logger.warning(f"[BrandingSeed] Échec d'upload du logo '{key}' : {upload_err}")
                entry = None
            if entry:
                logos.append(entry)
                changed = True
        branding.logos = logos or None

    # Galerie déjà présente : garantir un logo actif cohérent sans écraser
    # un choix explicite de l'utilisateur.
    if logos and not branding.default_logo_id:
        default_entry = (
            logos[0]
            if had_existing_logos
            else next(
                (entry for entry in logos if _is_default_logo(
                    entry, DEFAULT_LOGO_KEY, DEFAULT_LOGO_FILES[DEFAULT_LOGO_KEY]
                )),
                logos[0],
            )
        )
        branding.default_logo_id = default_entry.get("id")
        branding.logo_url = default_entry.get("url")
        changed = True
    elif branding.default_logo_id and not branding.logo_url:
        current = next(
            (entry for entry in logos if entry.get("id") == branding.default_logo_id),
            None,
        )
        if current:
            branding.logo_url = current.get("url")
            changed = True

    # Couleurs garanties (défensif, même si DEFAULT_BRANDING les couvre déjà)
    if not branding.background_color:
        branding.background_color = DEFAULT_BRANDING["background_color"]
        changed = True
    if not branding.text_color:
        branding.text_color = DEFAULT_BRANDING["text_color"]
        changed = True

    backgrounds = [entry for entry in (branding.backgrounds or []) if isinstance(entry, dict)]
    existing_bg_keys = {
        key
        for key, filename in DEFAULT_BACKGROUND_FILES.items()
        if any(_is_default_background(entry, key, filename) for entry in backgrounds)
    }
    missing_backgrounds = [
        (key, filename)
        for key, filename in DEFAULT_BACKGROUND_FILES.items()
        if key not in existing_bg_keys
    ]
    if missing_backgrounds:
        _ensure_public_logo_policy()
        for key, filename in missing_backgrounds:
            try:
                entry = _upload_default_background(branding.user_id, key, filename)
            except Exception as upload_err:  # pragma: no cover
                logger.warning(f"[BrandingSeed] Échec d'upload du fond '{key}' : {upload_err}")
                entry = None
            if entry:
                backgrounds.append(entry)
                changed = True
        branding.backgrounds = backgrounds or None

    selections = branding.default_backgrounds if isinstance(branding.default_backgrounds, dict) else {}
    fond1 = next(
        (
            entry for entry in backgrounds
            if _is_default_background(entry, DEFAULT_BACKGROUND_KEY, DEFAULT_BACKGROUND_FILES[DEFAULT_BACKGROUND_KEY])
        ),
        None,
    )
    if fond1 and fond1.get("id"):
        updated_selections = dict(selections)
        for format_name in BACKGROUND_FORMATS:
            if not updated_selections.get(format_name):
                updated_selections[format_name] = fond1["id"]
        if updated_selections != selections:
            branding.default_backgrounds = updated_selections
            changed = True

    if changed:
        try:
            db.commit()
            db.refresh(branding)
        except Exception as commit_err:  # pragma: no cover - dépend de la base
            logger.warning(f"[BrandingSeed] Échec de commit du branding : {commit_err}")
            db.rollback()


def get_or_create_branding(db: Session, user_id: str):
    """Récupère ou crée le branding d'un utilisateur (sans dépendre des endpoints)."""
    from app.models.company_branding import CompanyBranding

    branding = (
        db.query(CompanyBranding)
        .filter(CompanyBranding.user_id == user_id)
        .first()
    )
    if branding is None:
        branding = CompanyBranding(user_id=user_id, **DEFAULT_BRANDING)
        db.add(branding)
        db.commit()
        db.refresh(branding)
    return branding


def ensure_all_users_branding(db: Session) -> int:
    """
    Restaure les défauts pour TOUS les utilisateurs existants.

    Utilisé au démarrage. Échoue silencieusement par utilisateur pour ne jamais
    bloquer le lancement de l'application si MinIO ou la base est indisponible.
    Retourne le nombre d'utilisateurs traités avec succès.
    """
    from app.models.user import User

    processed = 0
    try:
        user_ids = [row[0] for row in db.query(User.id).all()]
    except Exception as query_err:  # pragma: no cover - dépend de la base
        logger.warning(f"[BrandingSeed] Impossible de lister les utilisateurs : {query_err}")
        return 0

    for user_id in user_ids:
        try:
            branding = get_or_create_branding(db, user_id)
            ensure_default_branding(db, branding)
            processed += 1
        except Exception as user_err:  # pragma: no cover - dépend de MinIO / base
            logger.warning(f"[BrandingSeed] Échec pour l'utilisateur {user_id} : {user_err}")
            db.rollback()
    return processed
