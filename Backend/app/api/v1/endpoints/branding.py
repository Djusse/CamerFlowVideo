"""
Endpoints API pour la gestion de l'identité visuelle (Branding) des utilisateurs.
Permet de définir les logos, couleurs et polices qui seront injectés dans les vidéos.
"""
import os
import uuid
import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.company_branding import CompanyBranding
from app.schemas.branding import BrandingCreate, BrandingUpdate, BrandingResponse
from app.core.minio_client import minio_client, MINIO_BUCKET

logger = logging.getLogger(__name__)
router = APIRouter()

DEFAULT_BRANDING = {
    "company_name": "Megasoft",
    "tagline": "amour, justice et intégrité",
    "website": "www.megasoftcm.com",
    "email": "megasoft@megasoftcm.com",
    "phone": "(+237) 222 318 123",
    "secondary_phone": "657 355 858",
    "address": "YAOUNDE - PO BOX: 7136",
    "primary_color": "#ffffff",
    "secondary_color": "#000000",
    "text_color": "#000000",
    "background_color": "#ffffff",
    "font_family": "Roboto",
}

# Limites de sécurité pour l'upload d'images
LOGO_MAX_BYTES = 5 * 1024 * 1024  # 5 Mo maximum
ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp", "image/svg+xml"}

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

def _get_or_create(db: Session, user_id: str) -> CompanyBranding:
    """
    Récupère le profil de branding existant ou en crée un nouveau par défaut.
    Garantit que l'utilisateur a toujours une entrée associée.
    """
    branding = db.query(CompanyBranding).filter(CompanyBranding.user_id == user_id).first()
    if not branding:
        branding = CompanyBranding(user_id=user_id, **DEFAULT_BRANDING)
        db.add(branding)
        db.commit()
        db.refresh(branding)
    else:
        changed = False
        for field, default in DEFAULT_BRANDING.items():
            if getattr(branding, field, None) is None:
                setattr(branding, field, default)
                changed = True
        if changed:
            db.commit()
            db.refresh(branding)
    return branding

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
    return branding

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

    # Mise à jour sélective des champs fournis
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(branding, field, value)

    db.commit()
    db.refresh(branding)
    return branding

@router.post("/upload-logo", response_model=BrandingResponse)
async def upload_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Téléverse et configure le logo de l'entreprise.
    Le fichier est stocké sur MinIO et l'URL est générée de façon à être accessible 
    par les services de rendu externes (JSON2Video).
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

    # Génération du chemin de stockage unique par utilisateur
    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else "png"
    object_name = f"branding/{current_user.id}/logo.{ext}"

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

    # --- Gestion des droits d'accès au logo ---
    # Pour que le logo apparaisse dans les vidéos, le service JSON2Video doit pouvoir le lire sans authentification.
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

    # Construction de l'URL d'accès permanente
    minio_endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000").rstrip("/")
    if not minio_endpoint.startswith(("http://", "https://")):
        minio_endpoint = f"https://{minio_endpoint}"
    logo_url = f"{minio_endpoint}/{MINIO_BUCKET}/{object_name}"

    # Liaison du logo au profil de branding
    branding = _get_or_create(db, current_user.id)
    branding.logo_url = logo_url
    db.commit()
    db.refresh(branding)

    logger.info(f"[Branding] Logo mis à jour pour {current_user.email}")
    return branding

@router.delete("/logo", response_model=BrandingResponse)
def delete_logo(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Supprime la référence au logo actuel.
    La vidéo sera générée sans logo.
    """
    branding = _get_or_create(db, current_user.id)
    branding.logo_url = None
    db.commit()
    db.refresh(branding)
    return branding
