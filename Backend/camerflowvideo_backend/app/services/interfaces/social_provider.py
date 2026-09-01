from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

class SocialProvider(ABC):
    """
    Classe de Base Abstraite pour les fournisseurs de réseaux sociaux (LinkedIn, YouTube, TikTok)
    """

    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Renvoie l'identifiant de la plateforme (ex: 'LINKEDIN', 'YOUTUBE')"""
        pass

    @abstractmethod
    async def get_authorization_url(self) -> str:
        """
        Renvoie l'URL d'autorisation OAuth.
        """
        pass
    
    @abstractmethod
    async def get_access_token(self, auth_code: str) -> Dict[str, Any]:
        """
        Échange le code contre un jeton d'accès (access token).
        """
        pass

    @abstractmethod
    async def upload_video(self, video_path: str, title: str, description: str, access_token: str, **kwargs) -> Dict[str, Any]:
        """
        Télécharge une vidéo finalisée vers la plateforme cible.
        """
        pass
