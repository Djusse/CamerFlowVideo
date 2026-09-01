import os
from dotenv import load_dotenv
from .video_generation.base import BaseVideoProvider
from .video_generation.mock import MockVideoProvider
from .video_generation.sora import SoraVideoProvider
from .video_generation.json2video import JSON2VideoProvider

load_dotenv()

def get_video_provider_by_name(provider_name: str) -> BaseVideoProvider:
    """
    Retourne une instance du fournisseur vidéo spécifié par son nom.
    Vérifie la présence des clés API nécessaires et bascule sur 'Mock' si elles manquent.
    """
    name = provider_name.upper()
    
    if name == "SORA":
        # Sora utilise généralement l'API OpenAI
        api_key = os.getenv("SORA_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not api_key:
            print(f"⚠️ [VideoProvider] SORA demandé mais SORA_API_KEY / OPENAI_API_KEY manquante. Mode simulated (MOCK).")
            return MockVideoProvider()
        return SoraVideoProvider(api_key=api_key)
    
    if name == "JSON2VIDEO":
        # Service externe spécialisé dans le rendu vidéo dynamique
        api_key = os.getenv("JSON2VIDEO_API_KEY")
        if not api_key:
            print(f"⚠️ [VideoProvider] JSON2VIDEO demandé mais JSON2VIDEO_API_KEY manquante. Mode simulated (MOCK).")
            return MockVideoProvider()
        return JSON2VideoProvider(api_key=api_key)
    
    # Par défaut sur Mock (simule la génération réussie)
    return MockVideoProvider()

def get_video_provider() -> BaseVideoProvider:
    """
    Fonction usine pour obtenir le fournisseur vidéo configuré par défaut.
    Lit la variable d'environnement VIDEO_PROVIDER.
    Valeurs supportées : 'SORA', 'JSON2VIDEO', 'MOCK'.
    """
    provider_type = os.getenv("VIDEO_PROVIDER", "MOCK").upper()
    print(f"[VideoProvider] Initialisation du fournisseur par défaut : {provider_type}")
    return get_video_provider_by_name(provider_type)

# Instance partagée à travers l'application (Singleton)
video_provider = get_video_provider()
