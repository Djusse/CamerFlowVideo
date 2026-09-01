from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

class VideoProvider(ABC):
    """
    Classe de Base Abstraite pour les fournisseurs de génération vidéo (D-ID, JSON2Video, etc.)
    """

    @abstractmethod
    async def create_avatar_video(self, script_text: str, avatar_id: str, voice_id: str, background_url: Optional[str] = None) -> str:
        """
        Initie une demande de génération de vidéo et renvoie un ID de travail/génération.
        """
        pass

    @abstractmethod
    async def check_video_status(self, video_id: str) -> Dict[str, Any]:
        """
        Vérifie l'état d'une génération de vidéo précédemment demandée.
        Renvoie l'état détaillé incluant le pourcentage, l'URL si terminée, etc.
        """
        pass

    @abstractmethod
    async def download_video(self, download_url: str) -> bytes:
        """
        Télécharge une vidéo finalisée.
        """
        pass
