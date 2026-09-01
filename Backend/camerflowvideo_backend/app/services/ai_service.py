import os
import json
from typing import Dict, Any
from app.services.script_generation.base import BaseScriptGenerator
from app.services.script_generation.openai import OpenAIScriptGenerator
from app.services.script_generation.fallback import FallbackScriptGenerator

from app.core.config import settings

class AIService:
    """
    Service de haut niveau pour l'interaction avec les modèles d'IA (LLM).
    Il encapsule la logique de choix du fournisseur (OpenAI par défaut)
    et gère les mécanismes de repli (fallback).
    """
    def __init__(self):
        self.provider = self._get_provider()

    def _get_provider(self) -> BaseScriptGenerator:
        """
        Initialise dynamiquement le fournisseur de script basé sur les variables d'environnement.
        Privilégie OpenAI avec le modèle gpt-4o-mini.
        """
        provider_type = os.getenv("SCRIPT_PROVIDER", getattr(settings, "SCRIPT_PROVIDER", "OPENAI")).upper()
        
        try:
            if provider_type == "OPENAI":
                api_key = getattr(settings, "OPENAI_API_KEY", os.getenv("OPENAI_API_KEY"))
                if api_key:
                    # Utilisation de gpt-4o-mini pour un bon compromis performance/coût
                    return OpenAIScriptGenerator(api_key=api_key, model_name="gpt-4o-mini")
                else:
                    print("Attention : OPENAI_API_KEY non trouvée dans la configuration.")
        
        except Exception as e:
            print(f"Erreur lors de l'initialisation du fournisseur de script {provider_type} : {e}")
            
        # Repli sur un générateur de secours (simulé ou service secondaire) en cas d'échec
        return FallbackScriptGenerator()

    async def generate_script(self, 
                              source_text: str, 
                              generation_params: Dict[str, Any]) -> str:
        """
        Génère le texte complet d'un script vidéo (narration, scènes, durée).
        """
        try:
            return await self.provider.generate_script(source_text, generation_params)
        except Exception as e:
            print(f"La génération de script a échoué avec le fournisseur principal : {e}")
            # Tentative immédiate avec le fournisseur de secours
            fallback = FallbackScriptGenerator()
            return await fallback.generate_script(source_text, generation_params)

    async def generate_post(self, 
                            script_content: str, 
                            platform: str,
                            style: str = "professional") -> str:
        """
        Génère une légende ou un post d'accompagnement pour les réseaux sociaux
        en se basant sur le contenu du script vidéo validé.
        """
        try:
            return await self.provider.generate_post(script_content, platform, style)
        except Exception as e:
            print(f"La génération de publication a échoué : {e}")
            fallback = FallbackScriptGenerator()
            return await fallback.generate_post(script_content, platform)

ai_service = AIService()
