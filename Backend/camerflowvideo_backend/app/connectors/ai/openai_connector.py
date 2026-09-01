"""
Connecteur pour l'API OpenAI GPT.
Implémente l'interface LLMProvider pour la génération de texte.
Utilise GPT-4o-mini par défaut avec température configurable.
Gère les erreurs d'API et la configuration manquante.
"""

import requests
from typing import Optional, List
from app.services.interfaces.llm_provider import LLMProvider
from app.core.config import settings
from app.core.exceptions import AIProviderError

class OpenAIConnector(LLMProvider):
    def __init__(self):
        if not settings.OPENAI_API_KEY:
            # On ne lève pas de ConfigurationError immédiatement pour que l'app puisse démarrer 
            # sans, mais on pourrait loguer un avertissement selon les besoins.
            pass
        self.api_key = settings.OPENAI_API_KEY
        self.base_url = "https://api.openai.com/v1"

    def generate_text(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        if not self.api_key:
            raise AIProviderError("OPENAI_API_KEY manquante.", "OpenAI")
            
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        data = {
            "model": kwargs.get("model", "gpt-4o-mini"),
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.7)
        }

        try:
            response = requests.post(f"{self.base_url}/chat/completions", headers=headers, json=data)
            response.raise_for_status()
            result = response.json()
            return result["choices"][0]["message"]["content"]
        except requests.exceptions.RequestException as e:
            raise AIProviderError(str(e), "OpenAI")

    async def async_generate_text(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        # L'utilisation de httpx ou aiohttp serait préférable en production. 
        # Pour la maquette d'abstraction, nous déléguons à la version synchrone.
        return self.generate_text(prompt, system_prompt, **kwargs)

    def generate_embeddings(self, text: str) -> List[float]:
        # Implémentation pour le point de terminaison des embeddings
        pass
