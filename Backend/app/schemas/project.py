from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List
from app.models.project import WorkflowStatus
from app.models.enums import VideoFormat

class ProjectBase(BaseModel):
    """Socle commun pour les données de projet."""
    name: str # Titre du projet
    status: Optional[WorkflowStatus] = WorkflowStatus.DRAFT # État dans le workflow global

class ProjectCreate(BaseModel):
    """Schéma de validation pour l'initialisation d'un nouveau projet."""
    name: str
    platforms: List[str] # Listes des réseaux cibles (ex: ["LINKEDIN", "TIKTOK"])

class ProjectUpdate(BaseModel):
    """Schéma permettant la modification partielle d'un projet."""
    name: Optional[str] = None
    status: Optional[WorkflowStatus] = None
    platforms: Optional[List[str]] = None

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
    source_documents: Optional[List[dict]] = []
    generation_params: Optional[dict] = None
    script_versions: Optional[List[dict]] = []
    video_versions: Optional[List[dict]] = []

class ProjectGenerationRequest(BaseModel):
    """
    Données requises pour déclencher le moteur d'IA (Étape 1 du workflow).
    Définit les contraintes créatives et techniques de la vidéo.
    """
    platforms: List[str]
    duration: int               # Durée cible en secondes (ex: 60)
    format: VideoFormat         # Résolution et ratio (PORTRAIT_HD, etc.)
    style: Optional[str] = None # Style éditorial (ex: "expert", "narratif")
    objective: Optional[str] = None # Objectif marketing (ex: "conversion")
