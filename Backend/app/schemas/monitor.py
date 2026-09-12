"""
Schémas Pydantic pour le monitoring et les logs système.
Structure les données de statut des services et les entrées de journal.
Utilisé pour le tableau de bord et le diagnostique.
"""

from datetime import datetime
from pydantic import BaseModel
from typing import Literal, List, Optional

class ServiceStatus(BaseModel):
    id: str
    name: str
    provider: str
    status: Literal["operational", "degraded", "down"]
    last_check: str
    error: Optional[str] = None
    details: Optional[str] = None

class LogEntry(BaseModel):
    id: str
    timestamp: str
    project_name: str
    step: str
    type: str
    severity: Literal["ERROR", "WARNING", "CRITICAL", "INFO"]
    message: str

class LogsResponse(BaseModel):
    items: List[LogEntry]
    total: int

class VideoMonitorItem(BaseModel):
    """Élément de contenu visible dans le moniteur global de l'utilisateur.

    Un élément peut être une vidéo ou un message LinkedIn issu du Pipeline V2.
    ``status`` décrit le traitement et ``publication_status`` décrit la
    diffusion sociale, afin d'afficher simultanément « prête » et « publiée ».
    """
    id: int | str
    source: str = "video_version"
    source_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: str
    project_type: str
    version: int
    status: str
    content_type: str = "video"
    publication_type: str = "video"
    platform: Optional[str] = None
    message_text: Optional[str] = None
    publication_status: str = "NOT_PUBLISHED"
    published_url: Optional[str] = None
    video_url: Optional[str] = None
    job_id: Optional[str] = None
    provider: Optional[str] = None
    duration: int = 0
    format: str = ""
    quality: str = "Standard"
    created_at: datetime
    updated_at: datetime


class DashboardStats(BaseModel):
    """Indicateurs clés affichés sur le tableau de bord (scopés par utilisateur)."""
    # Production
    videosGenerated: int            # Vidéos prêtes (status READY)
    scriptsGenerated: int           # Scripts générés (toutes versions)
    # Publications
    publicationsPublished: int      # Publications réussies (PUBLISHED)
    publicationsFailed: int         # Publications en échec (FAILED)
    publicationsScheduled: int      # Publications planifiées (SCHEDULED)
    successRate: float              # Taux de réussite de publication (0-100)
    # Ressources
    avgTargetDuration: str          # Durée cible moyenne des vidéos (ex: "1m 30s")
    storageUsed: float              # Espace de stockage réellement utilisé (octets)
