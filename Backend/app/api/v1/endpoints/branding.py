"""
Endpoints API pour la gestion de l'identité visuelle (Branding) des utilisateurs.
Permet de définir les logos, couleurs et polices qui seront injectés dans les vidéos.
"""
import os
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.company_branding import CompanyBranding
from app.core.branding_defaults import DEFAULT_BRANDING
from app.schemas.branding import BrandingCreate, BrandingUpdate, BrandingResponse, LogoItem
from app.core.minio_client import minio_client, MINIO_BUCKET
from app.services.branding_seed import ensure_default_branding

logger = logging.getLogger(__name__)
router = APIRouter()

# Défauts centralisés (source unique : app.core.branding_defaults)
# Conservé sous le même nom pour compatibilité avec d'éventuels imports externes.

# Limites de sécurité pour l'upload d'images
LOGO_MAX_BYTES = 5 * 1024 * 1024  # 5 Mo maximum
ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp", "image/svg+xml"}


class DefaultLogoPayload(BaseModel):
    """Corps de requête pour définir le logo par défaut."""
    logo_id: str


def _sanitize_logo_url(url: str | None) -> str | None:
    """
    Détecte et répare les URLs de logo corrompues présentant des duplications de protocole.
    Exemple de correction : 'http://https://...' -> 'https://...'
    """
    if not url:
        return url
    for bad_prefix in ("http://https://", "http://https//", "http://http://", "http://http//"):
        if url.startswith(bad_prefix):
            remainder = url[len(bad_prefix):]
            protocol = "https" if "https" in bad_prefix else "http"
            fixed = f"{protocol}://{remainder}"
            logger.warning(f"[Branding] URL logo corrompue réparée : {url!r} → {fixed!r}")
            return fixed
    return url


def _normalize_logos(branding: CompanyBranding) -> list[dict]:
    """Retourne la galerie de logos normalisée (tolère None / données historiques)."""
    logos = branding.logos or []
    if not isinstance(logos, list):
        return []
    return [l for l in logos if isinstance(l, dict)]


def _build_response(branding: CompanyBranding) -> BrandingResponse:
    """
    Construit la réponse en marquant le logo actif (`is_default`) et en garantissant
    une galerie cohérente, sans modifier les données persistées.
    """
    logos = _normalize_logos(branding)
    default_id = branding.default_logo_id
    items = [
        LogoItem(
            id=l.get("id", ""),
            url=l.get("url", ""),
            name=l.get("name"),
            uploaded_at=l.get("uploaded_at"),
            is_default=bool(default_id and l.get("id") == default_id),
        )
        for l in logos
    ]
    return BrandingResponse(
        id=branding.id,
        user_id=branding.user_id,
        company_name=branding.company_name,
        tagline=branding.tagline,
        website=branding.website,
        email=branding.email,
        phone=branding.phone,
        secondary_phone=branding.secondary_phone,
        address=branding.address,
        logo_url=branding.logo_url,
        primary_color=branding.primary_color,
        secondary_color=branding.secondary_color,
        text_color=branding.text_color,
        background_color=branding.background_color,
        font_family=branding.font_family,
        logos=items or None,
        default_logo_id=default_id,
    )


def _get_or_create(db: Session, user_id: str) -> CompanyBranding:
    """
    Récupère le profil de branding existant ou en crée un nouveau par défaut.
    Garantit la restauration des valeurs par défaut et le seed des logos.
    """
    branding = db.query(CompanyBranding).filter(CompanyBranding.user_id == user_id).first()
    if not branding:
        branding = CompanyBranding(user_id=user_id, **DEFAULT_BRANDING)
        db.add(branding)
        db.commit()
        db.refresh(branding)

    # Restauration des défauts + seed idempotent des deux logos
    try:
        ensure_default_branding(db, branding)
    except Exception as seed_err:  # pragma: no cover - ne doit jamais bloquer l'API
        logger.warning(f"[Branding] Seed des défauts impossible : {seed_err}")

    return branding


def _apply_public_policy() -> None:
    """Rend les logos accessibles publiquement (nécessaire au rendu vidéo externe)."""
    import json as _json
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
    except Exception as policy_err:
        logger.warning(f"[Branding] Échec de l'application de la politique publique : {policy_err}")


def _logo_public_url(object_name: str) -> str:
    """Construit l'URL d'accès permanente d'un logo."""
    minio_endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000").rstrip("/")
    if not minio_endpoint.startswith(("http://", "https://")):
        minio_endpoint = f"https://{minio_endpoint}"
    return f"{minio_endpoint}/{MINIO_BUCKET}/{object_name}"


@router.get("/", response_model=BrandingResponse)
def get_branding(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Consulte la charte graphique de l'entreprise associée à l'utilisateur.
    Vérifie et corrige automatiquement l'URL du logo si nécessaire.
    """
    branding = _get_or_create(db, current_user.id)
    clean_url = _sanitize_logo_url(branding.logo_url)
    if clean_url != branding.logo_url:
        branding.logo_url = clean_url
        db.commit()
        db.refresh(branding)
    return _build_response(branding)


@router.put("/", response_model=BrandingResponse)
def update_branding(
    payload: BrandingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Met à jour les informations textuelles et de style du branding (nom, couleurs, site web).
    """
    branding = _get_or_create(db, current_user.id)

    # Mise à jour sélective des champs fournis (logos gérés via endpoints dédiés)
    update_data = payload.model_dump(exclude_none=True)
    update_data.pop("logos", None)
    update_data.pop("default_logo_id", None)
    for field, value in update_data.items():
        setattr(branding, field, value)

    db.commit()
    db.refresh(branding)
    return _build_response(branding)


@router.post("/upload-logo", response_model=BrandingResponse)
async def upload_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Téléverse un logo et l'AJOUTE à la galerie de l'utilisateur.
    Le premier logo ajouté devient automatiquement le logo Actif si aucun ne l'est.
    """
    # Validation du format d'image
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Format non supporté : {file.content_type}. Formats admis : PNG, JPEG, WEBP, SVG.",
        )

    raw = await file.read()
    if len(raw) > LOGO_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Le fichier est trop volumineux (5 Mo max).",
        )

    # Génération d'un identifiant unique de logo et du chemin de stockage
    logo_id = str(uuid.uuid4())
    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else "png"
    object_name = f"branding/{current_user.id}/{logo_id}.{ext}"

    try:
        import io
        minio_client.put_object(
            MINIO_BUCKET,
            object_name,
            io.BytesIO(raw),
            length=len(raw),
            content_type=file.content_type,
        )
    except Exception as e:
        logger.error(f"[Branding] Échec de l'upload sur MinIO : {e}")
        raise HTTPException(status_code=500, detail="Erreur interne de stockage.")

    _apply_public_policy()
    logo_url = _logo_public_url(object_name)

    branding = _get_or_create(db, current_user.id)
    logos = _normalize_logos(branding)
    logos.append({
        "id": logo_id,
        "url": logo_url,
        "name": file.filename or f"Logo {logo_id[:8]}",
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    })
    branding.logos = logos

    # Le premier logo devient le logo actif
    if not branding.default_logo_id:
        branding.default_logo_id = logo_id
        branding.logo_url = logo_url

    db.commit()
    db.refresh(branding)

    logger.info(f"[Branding] Logo ajouté pour {current_user.email}")
    return _build_response(branding)


@router.put("/default-logo", response_model=BrandingResponse)
def set_default_logo(
    payload: DefaultLogoPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Définit le logo actif utilisé dans toutes les vidéos et synchronise `logo_url`.
    """
    branding = _get_or_create(db, current_user.id)
    logos = _normalize_logos(branding)

    target = next((l for l in logos if l.get("id") == payload.logo_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Logo introuvable dans la galerie.")

    branding.default_logo_id = target.get("id")
    branding.logo_url = target.get("url")
    db.commit()
    db.refresh(branding)
    return _build_response(branding)


@router.delete("/logo/{logo_id}", response_model=BrandingResponse)
def delete_logo_by_id(
    logo_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Supprime un logo précis de la galerie (et son objet MinIO).
    Réassigne un logo actif si le logo supprimé était celui par défaut.
    """
    branding = _get_or_create(db, current_user.id)
    logos = _normalize_logos(branding)

    target = next((l for l in logos if l.get("id") == logo_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Logo introuvable dans la galerie.")

    # Suppression de l'objet MinIO (best effort)
    try:
        object_name = f"branding/{current_user.id}/{logo_id}.png"
        minio_client.remove_object(MINIO_BUCKET, object_name)
    except Exception as remove_err:
        logger.warning(f"[Branding] Suppression MinIO impossible pour {logo_id} : {remove_err}")

    remaining = [l for l in logos if l.get("id") != logo_id]
    branding.logos = remaining

    if branding.default_logo_id == logo_id:
        if remaining:
            branding.default_logo_id = remaining[0].get("id")
            branding.logo_url = remaining[0].get("url")
        else:
            branding.default_logo_id = None
            branding.logo_url = None

    db.commit()
    db.refresh(branding)
    return _build_response(branding)


@router.delete("/logo", response_model=BrandingResponse)
def delete_logo(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Supprime la référence au logo actuel (route conservée pour compatibilité).
    Le logo actif est retiré de la galerie ; la vidéo sera générée sans logo si vide.
    """
    branding = _get_or_create(db, current_user.id)
    logos = _normalize_logos(branding)
    active_id = branding.default_logo_id

    if active_id:
        branding.logos = [l for l in logos if l.get("id") != active_id]

    branding.default_logo_id = None
    branding.logo_url = None
    db.commit()
    db.refresh(branding)
    return _build_response(branding)
