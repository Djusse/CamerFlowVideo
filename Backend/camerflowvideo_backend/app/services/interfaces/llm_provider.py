from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional

class LLMProvider(ABC):
    """
    Classe de Base Abstraite pour les fournisseurs de modèles de langage à grande échelle (OpenAI, Anthropic, etc.)
    """
    
    @abstractmethod
    def generate_text(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        """
        Génère du texte basé sur une instruction (prompt).
        """
        pass

    @abstractmethod
    async def async_generate_text(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        """
        Génération asynchrone de texte.
        """
        pass

    @abstractmethod
    def generate_embeddings(self, text: str) -> List[float]:
        """
        Génère des plongements (embeddings) pour les recherches dans les bases de données vectorielles.
        """
        pass
