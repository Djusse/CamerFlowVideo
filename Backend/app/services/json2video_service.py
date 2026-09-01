import httpx
import os
from typing import Dict, Any, Optional
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class JSON2VideoService:
    """Service pour interagir avec l'API JSON2Video"""
    
    def __init__(self):
        self.api_key = os.getenv("JSON2VIDEO_API_KEY")
        self.base_url = "https://api.json2video.com/v2"
        self.headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
    
    async def create_video_from_script(self, script: str, voice: str = "en-US-JennyNeural", 
                                     resolution: str = "full-hd", quality: str = "high") -> Dict[str, Any]:
        """
        Créer une vidéo à partir d'un script texte
        
        Args:
            script: Le texte du script à transformer en vidéo
            voice: La voix à utiliser pour le text-to-speech
            resolution: Résolution de la vidéo (full-hd, hd, etc.)
            quality: Qualité de la vidéo (high, medium, low)
        
        Returns:
            Dict contenant le project_id et les informations de la vidéo
        """
        if not self.api_key:
            raise ValueError("JSON2Video API key non configurée")
        
        # Créer le JSON pour la vidéo
        movie_json = {
            "resolution": resolution,
            "quality": quality,
            "scenes": [
                {
                    "comment": "Script Scene",
                    "elements": [
                        {
                            "type": "image",
                            "src": "https://images.unsplash.com/photo-1579546929518-9e396f3cc809?q=80&w=1920&auto=format&fit=crop",
                            "scale": {"width": 1920, "height": 1080}
                        },
                        {
                            "type": "voice",
                            "text": script,
                            "voice": voice,
                            "start": 0.5
                        },
                        {
                            "type": "text",
                            "text": self._extract_title_from_script(script),
                            "x": 960,
                            "y": 200,
                            "width": 1600,
                            "height": 200,
                            "font_family": "Roboto",
                            "font_size": 48,
                            "color": "#ffffff",
                            "background_color": "#00000080",
                            "align": "center",
                            "start": 0,
                            "duration": 3
                        }
                    ]
                }
            ]
        }
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    f"{self.base_url}/movies",
                    headers=self.headers,
                    json=movie_json
                )
                response.raise_for_status()
                
                result = response.json()
                logger.info(f"Vidéo JSON2Video créée avec project_id: {result.get('project')}")
                return result
                
            except httpx.HTTPStatusError as e:
                logger.error(f"Erreur HTTP JSON2Video: {e.response.status_code} - {e.response.text}")
                raise Exception(f"Erreur lors de la création de la vidéo: {e.response.text}")
            except Exception as e:
                logger.error(f"Erreur lors de la création de la vidéo JSON2Video: {str(e)}")
                raise
    
    async def get_video_status(self, project_id: str) -> Dict[str, Any]:
        """
        Vérifier le statut d'une vidéo en cours de génération
        
        Args:
            project_id: L'ID du projet vidéo
        
        Returns:
            Dict contenant le statut et les informations de la vidéo
        """
        if not self.api_key:
            raise ValueError("JSON2Video API key non configurée")
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"{self.base_url}/movies",
                    headers=self.headers,
                    params={"project": project_id}
                )
                response.raise_for_status()
                
                result = response.json()
                return result
                
            except httpx.HTTPStatusError as e:
                logger.error(f"Erreur HTTP JSON2Video: {e.response.status_code} - {e.response.text}")
                raise Exception(f"Erreur lors de la vérification du statut: {e.response.text}")
            except Exception as e:
                logger.error(f"Erreur lors de la vérification du statut JSON2Video: {str(e)}")
                raise
    
    async def download_video(self, project_id: str, output_path: str) -> str:
        """
        Télécharger une vidéo générée
        
        Args:
            project_id: L'ID du projet vidéo
            output_path: Le chemin où sauvegarder la vidéo
        
        Returns:
            Le chemin du fichier vidéo téléchargé
        """
        if not self.api_key:
            raise ValueError("JSON2Video API key non configurée")
        
        # D'abord vérifier que la vidéo est prête
        status = await self.get_video_status(project_id)
        
        if not status.get("success", False):
            raise Exception(f"La vidéo n'est pas prête ou a échoué: {status}")
        
        video_url = status.get("movie", {}).get("url")
        if not video_url:
            raise Exception("URL de la vidéo non disponible")
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(video_url)
                response.raise_for_status()
                
                with open(output_path, "wb") as f:
                    f.write(response.content)
                
                logger.info(f"Vidéo téléchargée: {output_path}")
                return output_path
                
            except httpx.HTTPStatusError as e:
                logger.error(f"Erreur HTTP lors du téléchargement: {e.response.status_code}")
                raise Exception(f"Erreur lors du téléchargement de la vidéo: {e.response.text}")
            except Exception as e:
                logger.error(f"Erreur lors du téléchargement de la vidéo: {str(e)}")
                raise
    
    def _extract_title_from_script(self, script: str) -> str:
        """Extraire un titre à partir des premières lignes du script"""
        lines = script.strip().split('\n')
        if lines:
            # Prendre la première ligne, limiter à 50 caractères
            title = lines[0].strip()
            if len(title) > 50:
                title = title[:47] + "..."
            return title
        return "Vidéo générée"
    
    async def get_available_voices(self) -> Dict[str, Any]:
        """
        Obtenir la liste des voix disponibles (si l'API le permet)
        Pour l'instant, retourne les voix communes supportées
        """
        return {
            "voices": [
                {"id": "en-US-JennyNeural", "name": "Jenny (US English)", "language": "en-US"},
                {"id": "en-US-GuyNeural", "name": "Guy (US English)", "language": "en-US"},
                {"id": "fr-FR-DeniseNeural", "name": "Denise (French)", "language": "fr-FR"},
                {"id": "fr-FR-HenriNeural", "name": "Henri (French)", "language": "fr-FR"},
            ]
        }

# Instance globale du service
json2video_service = JSON2VideoService()
