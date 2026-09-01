import uuid
from typing import Dict, Any
from app.models.enums import VideoFormat, VideoStatus
from .base import BaseVideoProvider

class MockVideoProvider(BaseVideoProvider):
    @property
    def provider_type(self) -> str:
        return "mock"

    def __init__(self):
        self.api_key = None
        self.base_url = "https://api.video-provider.com"

    def render_video(self, 
                    script_content: str, 
                    generation_params: Dict[str, Any], 
                    output_format: VideoFormat) -> str:
        
        video_id = str(uuid.uuid4())
        print(f"[MOCKS] Rendu vidéo avec ID : {video_id} (Format : {output_format})")
        
        # 1. Analyser le script (démonstration d'utilisation)
        try:
            import json
            scenes = json.loads(script_content)
            print(f"[MOCK] {len(scenes)} scènes trouvées dans le script.")
            for s in scenes[:2]: # Logue les 2 premières scènes comme échantillon
                print(f"[MOCK]  - Scène {s.get('index')}: {s.get('visual_description')[:50]}...")
        except:
            print(f"[MOCK] Le contenu du script n'est pas du JSON (Longueur: {len(script_content)})")
        
        # Dans un flux asynchrone réel, nous stockerions cet ID de tâche et interrogerions plus tard.
        # Ici, nous retournons simplement une URL fictive immédiatement, mais l'orchestrateur gère le statut 'processing' via la BD.
        
        # URL d'exemple pour une vidéo échantillon
        mock_video_url = "https://storage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4"
        
        # Simulation de délai
        # import time
        # time.sleep(2) 
        
        return mock_video_url

    def get_render_status(self, render_id: str) -> Dict[str, Any]:
        """
        Vérification fictive du statut
        """
        return {
            "render_id": render_id,
            "status": "completed",
            "progress": 100,
            "video_url": "https://storage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
            "error": None
        }

    def download_video(self, video_url: str, local_path: str) -> bool:
        """
        Téléchargement fictif
        """
        print(f"[MOCK] Téléchargement de la vidéo depuis {video_url} vers {local_path}")
        return True
