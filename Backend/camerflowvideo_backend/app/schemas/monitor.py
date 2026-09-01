"""
Schémas Pydantic pour le monitoring et les logs système.
Structure les données de statut des services et les entrées de journal.
Utilisé pour le tableau de bord et le diagnostique.
"""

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

class DashboardStats(BaseModel):
    videosGenerated: int
    avgGenTime: str
    storageUsed: float
