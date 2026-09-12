"""
Routeur FastAPI pour la gestion des Prompt Templates (Pipeline V2).

Expose les endpoints permettant à un utilisateur authentifié de :
- Lister tous les templates disponibles
- Consulter le détail d'un template spécifique
- Modifier le corps d'un template
- Réinitialiser un template à sa version par défaut (seed)

Requirements : 3.1, 3.2, 3.4, 3.5
"""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.services.prompt_template_service import PromptTemplateService

router = APIRouter()
service = PromptTemplateService()


# ---------------------------------------------------------------------------
# Schémas de requête
# ---------------------------------------------------------------------------

class UpdateTemplateRequest(BaseModel):
    """Corps de la requête PATCH pour mettre à jour le body d'un template."""
    body: str


# ---------------------------------------------------------------------------
# Helpers de sérialisation
# ---------------------------------------------------------------------------

def _template_to_dict(template) -> Dict[str, Any]:
    """Convertit un objet PromptTemplate en dictionnaire JSON-serialisable."""
    return {
        "id": template.id,
        "name": template.name,
        "category": template.category,
        "content_type": template.content_type,
        "platform": template.platform,
        "publication_type": template.publication_type,
        "body": template.body,
        "default_body": template.default_body,
        "updated_at": template.updated_at.isoformat() if template.updated_at else None,
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/", response_model=List[Dict[str, Any]])
def list_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retourne la liste de tous les Prompt Templates disponibles.

    Chaque entrée expose : id, name, category, content_type, platform,
    publication_type, body, default_body, updated_at.

    **Requires:** JWT Bearer token.
    **Requirements:** 3.1
    """
    templates = service.get_all(db)
    if not templates:
        service.migrate_seeds(db)
        templates = service.get_all(db)
    return [_template_to_dict(t) for t in templates]


@router.get("/{template_id}", response_model=Dict[str, Any])
def get_template(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retourne le détail complet d'un Prompt Template identifié par son UUID.

    Affiche le contenu éditable (body) ainsi que les variables disponibles
    sous forme de champ `default_body` de référence.

    **Requires:** JWT Bearer token.
    **Requirements:** 3.2
    """
    template = service.get_by_id(db, template_id)
    if template is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template '{template_id}' introuvable.",
        )
    return _template_to_dict(template)


@router.patch("/{template_id}", response_model=Dict[str, Any])
def update_template(
    template_id: str,
    payload: UpdateTemplateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Met à jour le texte libre d'un template sans modifier ses variables.

    Les tokens entre doubles accolades doivent rester strictement identiques,
    dans le même ordre et avec le même nombre d'occurrences.
    """
    template = service.get_by_id(db, template_id)
    if template is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template '{template_id}' introuvable.",
        )
    try:
        updated = service.update(db, template_id, payload.body)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return _template_to_dict(updated)


@router.post("/{template_id}/reset", response_model=Dict[str, Any])
def reset_template(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Réinitialise un template si ses variables protégées restent compatibles."""
    template = service.get_by_id(db, template_id)
    if template is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template '{template_id}' introuvable.",
        )
    try:
        reset = service.reset(db, template_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return _template_to_dict(reset)
