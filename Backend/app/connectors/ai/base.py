"""
Interface abstraite LLMProvider pour les connecteurs IA du Pipeline V2.

Définit le contrat async que doivent respecter tous les fournisseurs LLM :
- GeminiConnector  (gemini-2.0-flash,          principal)
- GroqConnector    (llama-3.3-70b-versatile,   fallback 1)
- OllamaConnector  (mistral,                   fallback 2)
"""

from abc import ABC, abstractmethod
from typing import Optional


class LLMProvider(ABC):
    """
    Classe de base abstraite pour les fournisseurs de modèles de langage
    utilisés dans le Pipeline V2.

    Chaque fournisseur doit implémenter :
    - `async_generate_text` : génération de texte asynchrone à partir d'un prompt.
    """

    @abstractmethod
    async def async_generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> str:
        """
        Génère du texte de manière asynchrone à partir d'un prompt utilisateur.

        Args:
            prompt:        Le prompt principal (instruction ou question).
            system_prompt: Instructions système optionnelles transmises au modèle.
            **kwargs:      Paramètres supplémentaires propres au fournisseur
                           (ex: temperature, max_tokens, top_p…).

        Returns:
            Le texte généré par le modèle sous forme de chaîne.

        Raises:
            AIProviderError: En cas d'erreur réseau, de rate-limit ou de
                             configuration manquante.
        """
        ...
