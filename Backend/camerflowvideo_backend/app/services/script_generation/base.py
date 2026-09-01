from abc import ABC, abstractmethod
from typing import Dict, Any, List

class BaseScriptGenerator(ABC):
    @abstractmethod
    async def generate_script(self, 
                              source_text: str, 
                              generation_params: Dict[str, Any]) -> str:
        """
        Génère un script JSON structuré basé sur le texte source.
        """
        pass

    @abstractmethod
    async def generate_post(self, 
                            script_content: str, 
                            platform: str,
                            style: str = "professional") -> str:
        """
        Génère une publication pour les réseaux sociaux basée sur le script.
        """
        pass
