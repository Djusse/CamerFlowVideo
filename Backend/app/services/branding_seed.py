"""
Seed idempotent du branding par défaut.

Garantit qu'AUCUNE valeur par défaut n'est perdue :
- restaure les champs vides (None / chaîne vide) depuis `branding_defaults` ;
- crée les deux logos par défaut (fond clair / fond sombre) si la galerie est vide,
  avec `logo_pour_fond_blanc.png` comme logo actif ;
- garantit `background_color = #ffffff` et `text_color = #000000`.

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
    BRANDING_ASSETS_DIR,
    DEFAULT_BRANDING,
    DEFAULT_LOGO_FILES,
    DEFAULT_LOGO_KEY,
)
from app.core.minio_client import MINIO_BUCKET, minio_client

logger = logging.getLogger(__name__)

# Libellés lisibles pour la galerie
DEFAULT_LOGO_LABELS = {
    "blanc": "Logo par défaut (fond clair)",
    "noir": "Logo alternatif (fond sombre)",
}


def _build_logo_url(object_name: str) -> str:
    """Construit l'URL publique d'un logo, alignée sur la logique de l'endpoint branding."""
    minio_endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000").rstrip("/")
    if not minio_endpoint.startswith(("http://", "https://")):
        minio_endpoint = f"https://{minio_endpoint}"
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


def ensure_default_branding(db: Session, branding) -> None:
    """
    Applique la restauration des défauts et le seed des deux logos par défaut.

    Idempotent : sûr à appeler à chaque lecture. En cas d'échec MinIO, seuls les
    champs texte sont restaurés ; le seed des logos sera retenté plus tard.
    """
    changed = restore_default_fields(branding)

    logos = branding.logos or []
    if not logos:
        # Politique publique appliquée une seule fois, au moment du seed
        _ensure_public_logo_policy()
        created: list[tuple[str, dict]] = []
        for key, filename in DEFAULT_LOGO_FILES.items():
            try:
                entry = _upload_default_logo(branding.user_id, key, filename)
            except Exception as upload_err:  # pragma: no cover - dépend de MinIO
                logger.warning(f"[BrandingSeed] Échec d'upload du logo '{key}' : {upload_err}")
                entry = None
            if entry:
                created.append((key, entry))

        if created:
            branding.logos = [entry for _, entry in created]
            default_entry = next(
                (entry for key, entry in created if key == DEFAULT_LOGO_KEY),
                created[0][1],
            )
            branding.default_logo_id = default_entry["id"]
            branding.logo_url = default_entry["url"]
            changed = True
    else:
        # Galerie déjà présente : garantir un logo actif cohérent
        if not branding.default_logo_id:
            first = logos[0]
            branding.default_logo_id = first.get("id")
            branding.logo_url = first.get("url")
            changed = True
        elif not branding.logo_url:
            current = next(
                (l for l in logos if l.get("id") == branding.default_logo_id),
                None,
            )
            if current:
                branding.logo_url = current.get("url")
                changed = True

    # Couleurs garanties (défensif, même si DEFAULT_BRANDING les couvre déjà)
    if not branding.background_color:
        branding.background_color = "#ffffff"
        changed = True
    if not branding.text_color:
        branding.text_color = "#000000"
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
