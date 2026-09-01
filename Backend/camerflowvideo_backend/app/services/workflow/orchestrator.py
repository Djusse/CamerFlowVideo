from typing import Optional
from sqlalchemy.orm import Session
from app.services.interfaces.llm_provider import LLMProvider
from app.services.interfaces.video_provider import VideoProvider
from app.services.interfaces.social_provider import SocialProvider
from app.core.exceptions import AppError, AIProviderError, VideoGenerationError, SocialPublishingError

class MasterOrchestrator:
    """
    Classe d'orchestration principale qui coordonne le cycle de vie de la génération 
    à la publication, en passant par des interfaces de fournisseurs définies.
    """
    def __init__(self, 
                 llm_provider: LLMProvider, 
                 video_provider: VideoProvider, 
                 social_provider: Optional[SocialProvider] = None):
        self.llm = llm_provider
        self.video = video_provider
        self.social = social_provider

    async def generate_script(self, prompt: str) -> str:
        try:
            return await self.llm.async_generate_text(prompt=prompt, system_prompt="Vous êtes un scénariste vidéo expert.")
        except Exception as e:
            raise AIProviderError(f"Échec de la génération du script : {str(e)}", "LLM")

    async def generate_video(self, script_text: str, avatar_id: str = "default") -> str:
        try:
            return await self.video.create_avatar_video(script_text, avatar_id, voice_id="default", background_url=None)
        except Exception as e:
            raise VideoGenerationError(f"Échec de la génération de la vidéo : {str(e)}", "VideoGen")

    async def publish_video(self, video_path: str, caption: str, access_token: str) -> str:
        if not self.social:
            raise SocialPublishingError("Le fournisseur social n'est pas configuré pour ce workflow.", "Social")
        try:
            result = await self.social.upload_video(video_path, "Nouvelle Vidéo", caption, access_token)
            return result.get("platform_post_id", "published")
        except Exception as e:
            raise SocialPublishingError(f"Échec de la publication : {str(e)}", self.social.platform_name)

    async def full_pipeline(self, initial_idea: str, avatar_id: str, access_token: str) -> dict:
        """
        Exécute un pipeline IA complet : Script -> Vidéo -> Publication
        """
        print(f"Démarrage du pipeline d'orchestration pour l'idée : {initial_idea}")
        
        # 1. Génération du script
        script = await self.generate_script(initial_idea)
        
        # 2. Génération de la vidéo
        video_id = await self.generate_video(script, avatar_id)
        
        # Note : Le suivi de l'état de la vidéo (polling) se fait généralement ici...
        # video_data = await self.video.check_video_status(video_id)
        
        # 3. Publication (Simulée après que la vidéo soit prête et téléchargée)
        # post_id = await self.publish_video("chemin/vers/video_telechargee.mp4", script, access_token)
        
        return {
            "status": "success",
            "script": script,
            "video_job_id": video_id,
            "message": "Pipeline exécuté avec succès via les couches d'abstraction."
        }
