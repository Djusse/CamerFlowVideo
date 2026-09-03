import os
import json
import logging
from typing import Dict, Any, List
from app.services.script_generation.base import BaseScriptGenerator
from app.services.script_generation.gemini import GeminiScriptGenerator
from app.services.script_generation.groq import GroqScriptGenerator
from app.services.script_generation.openai import OpenAIScriptGenerator

from app.core.config import settings

logger = logging.getLogger(__name__)

class AIService:
    """
    Service de haut niveau pour l'interaction avec les modèles d'IA (LLM).
    Favorise la stack 100% gratuite (Gemini -> Groq).
    Si ni Gemini ni Groq ne répondent, la génération échoue avec une erreur explicite (pas de mode repli local).
    """
    def _get_active_providers(self) -> List[BaseScriptGenerator]:
        providers = []
        
        # 1. Google Gemini Flash (Gratuit)
        gemini_key = getattr(settings, "GEMINI_API_KEY", os.getenv("GEMINI_API_KEY"))
        if gemini_key:
            try:
                providers.append(GeminiScriptGenerator())
                logger.info("AIService : Provider Gemini activé.")
            except Exception as e:
                logger.warning(f"AIService : Échec de l'activation de Gemini : {e}")

        # 2. Groq LLaMA 3.3 70B (Gratuit)
        groq_key = getattr(settings, "GROQ_API_KEY", os.getenv("GROQ_API_KEY"))
        if groq_key:
            try:
                providers.append(GroqScriptGenerator())
                logger.info("AIService : Provider Groq activé.")
            except Exception as e:
                logger.warning(f"AIService : Échec de l'activation de Groq : {e}")

        # 3. OpenAI (si configuré)
        openai_key = getattr(settings, "OPENAI_API_KEY", os.getenv("OPENAI_API_KEY"))
        if openai_key:
            try:
                providers.append(OpenAIScriptGenerator(api_key=openai_key))
                logger.info("AIService : Provider OpenAI activé.")
            except Exception as e:
                logger.warning(f"AIService : Échec de l'activation de OpenAI : {e}")

        return providers

    async def generate_script(self, 
                              source_text: str, 
                              generation_params: Dict[str, Any]) -> str:
        """
        Génère le texte complet d'un script vidéo via Gemini ou Groq.
        Lève une exception si les services IA échouent.
        """
        providers = self._get_active_providers()

        if not providers:
            raise RuntimeError(
                "Aucun service IA configuré. Veuillez vérifier la présence de GEMINI_API_KEY ou GROQ_API_KEY dans vos paramètres."
            )

        errors = []
        for p in providers:
            try:
                logger.info(f"Tentative de génération de script avec {type(p).__name__}...")
                return await p.generate_script(source_text, generation_params)
            except Exception as e:
                err_msg = f"{type(p).__name__}: {e}"
                logger.warning(f"Le provider {type(p).__name__} a échoué : {e}. Tentative du suivant...")
                errors.append(err_msg)

        # Si tous les providers IA ont échoué
        raise RuntimeError(
            f"Échec de la génération par l'IA. Les services (Gemini / Groq) sont indisponibles. Détails : {'; '.join(errors)}"
        )

    async def generate_post(self, 
                            script_content: str, 
                            platform: str,
                            style: str = "professional") -> str:
        """
        Génère une légende ou un post d'accompagnement pour les réseaux sociaux via l'IA.
        """
        providers = self._get_active_providers()
        errors = []

        for p in providers:
            try:
                return await p.generate_post(script_content, platform, style)
            except Exception as e:
                logger.warning(f"Génération de post échouée pour {type(p).__name__} : {e}")
                errors.append(f"{type(p).__name__}: {e}")

        raise RuntimeError(
            f"Échec de la génération de publication par l'IA (Gemini / Groq indisponibles)."
        )

ai_service = AIService()
