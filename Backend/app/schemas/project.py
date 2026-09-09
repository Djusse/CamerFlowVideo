from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Any
from app.models.project import WorkflowStatus, PublicationType
from app.models.enums import VideoFormat

class GenerationParamsResponse(BaseModel):
    """Sérialisation des paramètres de génération incluant les termes extraits."""
    id: Optional[str] = None
    category: Optional[str] = None
    extracted_terms: Optional[Any] = None
    format: Optional[str] = None
    duration_target_sec: Optional[int] = None

    class Config:
        from_attributes = True

class SourceDocumentResponse(BaseModel):
    id: Optional[str] = None
    type: Optional[str] = None
    filename: Optional[str] = None
    url: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ScriptVersionResponse(BaseModel):
    id: Optional[str] = None
    version: Optional[int] = None
    validated: Optional[bool] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class VideoVersionResponse(BaseModel):
    id: Optional[str] = None
    status: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ProjectBase(BaseModel):
    """Socle commun pour les données de projet."""
    name: str # Titre du projet
    status: Optional[WorkflowStatus] = WorkflowStatus.DRAFT # État dans le workflow global
    publication_type: PublicationType = PublicationType.VIDEO

class ProjectCreate(BaseModel):
    """Schéma de validation pour l'initialisation d'un nouveau projet."""
    name: str
    platforms: List[str] # Listes des réseaux cibles (ex: ["LINKEDIN", "TIKTOK"])
    publication_type: PublicationType = PublicationType.VIDEO

class ProjectUpdate(BaseModel):
    """Schéma permettant la modification partielle d'un projet."""
    name: Optional[str] = None
    status: Optional[WorkflowStatus] = None
    platforms: Optional[List[str]] = None
    publication_type: Optional[PublicationType] = None

class ProjectResponse(ProjectBase):
    """Format de sortie standard d'un projet renvoyé par l'API."""
    id: str
    created_at: datetime
    user_id: str
    platforms: List[str] = []

    class Config:
        from_attributes = True # Compatibilité avec les objets SQLAlchemy

class ProjectWithDetails(ProjectResponse):
    """
    Vue détaillée d'un projet incluant toutes ses dépendances.
    Utilisé pour l'affichage complet d'un tableau de bord projet.
    """
    source_documents: Optional[List[SourceDocumentResponse]] = []
    generation_params: Optional[GenerationParamsResponse] = None
    script_versions: Optional[List[ScriptVersionResponse]] = []
    video_versions: Optional[List[VideoVersionResponse]] = []
    # Données pipeline (si projet créé via Pipeline V2)
    pipeline_row_id: Optional[str] = None
    video_url: Optional[str] = None  # URL de la vidéo générée
    published_url: Optional[str] = None  # URL de la publication externe
    script: Optional[str] = None  # Script généré

class ProjectGenerationRequest(BaseModel):
    """
    Données requises pour déclencher le moteur d'IA (Étape 1 du workflow).
    Définit les contraintes créatives et techniques de la vidéo.
    """
    platforms: List[str]
    duration: int               # Durée cible en secondes (ex: 60)
    format: VideoFormat         # Résolution et ratio (PORTRAIT_HD, etc.)
    category: Optional[str] = "LOGICIEL" # LOGICIEL, FORMATION, SERVICE, PRODUIT
    style: Optional[str] = None # Style éditorial (ex: "expert", "narratif")
    objective: Optional[str] = None # Objectif marketing (ex: "conversion")
