from abc import ABC, abstractmethod
from typing import Dict, Any
from app.models.enums import VideoFormat, VideoStatus

class BaseVideoProvider(ABC):
    @property
    @abstractmethod
    def provider_type(self) -> str:
        """Retourne le type de fournisseur (sora, json2video, etc.)"""
        pass

    @abstractmethod
    def render_video(self, 
                    script_content: str,
                    generation_params: Dict[str, Any],
                    output_format: VideoFormat) -> str:
        """
        Génère une vidéo basée sur le script et les paramètres de génération.
        Retourne l'URL de la vidéo ou un identifiant.
        """
        pass

    @abstractmethod
    def get_render_status(self, render_id: str) -> Dict[str, Any]:
        """
        Vérifie le statut d'une tâche de rendu vidéo.
        """
        pass
    
    @abstractmethod
    def download_video(self, video_url: str, local_path: str) -> bool:
        """
        Télécharge la vidéo générée depuis le fournisseur.
        """
        pass
