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
    """Vidéo visible dans le moniteur global de l'utilisateur.

    ``id`` accepte un entier (VideoVersion legacy) ou un UUID (PipelineRow).
    ``source`` permet au frontend et aux futurs traitements de distinguer les
    deux systèmes sans perdre les lignes Pipeline V2.
    """
    id: int | str
    source: str = "video_version"
    source_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: str
    project_type: str
    version: int
    status: str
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
