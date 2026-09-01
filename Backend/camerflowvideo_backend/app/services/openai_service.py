"""
Service OpenAI pour la génération de texte avec GPT-4o mini
"""

import openai
from typing import Optional
import logging
from app.core.config import settings

logger = logging.getLogger(__name__)

class OpenAIService:
    def __init__(self):
        """Initialiser le client OpenAI avec la clé API depuis les settings"""
        self.client = openai.OpenAI(
            api_key=getattr(settings, 'OPENAI_API_KEY', None)
        )
        
        if not self.client.api_key:
            logger.warning("OpenAI API key non configurée")

    async def generate_text(
        self,
        prompt: str,
        model: str = "gpt-4o-mini",
        max_tokens: int = 150,
        temperature: float = 0.7
    ) -> str:
        """
        Générer du texte avec OpenAI GPT-4o mini
        
        Args:
            prompt: Le prompt pour la génération
            model: Le modèle à utiliser (défaut: gpt-4o-mini)
            max_tokens: Nombre maximum de tokens
            temperature: Température pour la génération
            
        Returns:
            Le texte généré
        """
        try:
            if not self.client.api_key:
                raise ValueError("OpenAI API key non configurée")
            
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=max_tokens,
                temperature=temperature
            )
            
            generated_text = response.choices[0].message.content
            if not generated_text:
                raise ValueError("Pas de contenu généré")
                
            logger.info(f"Texte généré avec succès ({len(generated_text)} caractères)")
            return generated_text.strip()
            
        except Exception as e:
            logger.error(f"Erreur lors de la génération OpenAI: {str(e)}")
            raise Exception(f"Erreur lors de la génération de texte: {str(e)}")

    async def generate_caption_from_script(
        self,
        script: str,
        max_length: int = 250
    ) -> str:
        """
        Générer une légende optimisée pour les réseaux sociaux basée sur un script.
        Garantie : résultat ≤ 255 caractères, sans Markdown, sans retour à la ligne.
        """
        prompt = f"""Tu es un expert en marketing sur les réseaux sociaux.

Écris UNE SEULE et unique phrase d'accroche pour cette vidéo.

Sujet de la vidéo : {script[:400]}

Règles STRICTES :
- Une seule phrase, courte et punchy (style TikTok/Shorts)
- Pas de Markdown : INTERDIT d'utiliser ** * # _ ` ou des listes numérotées
- Pas de retour à la ligne
- 1 ou 2 emojis max au début ou à la fin
- 1 hashtag court à la fin (ex: #Marketing)
- En français
- Moins de 150 caractères

Écris SEULEMENT la phrase, rien d'autre."""

        raw = await self.generate_text(
            prompt=prompt,
            model="gpt-4o-mini",
            max_tokens=80,
            temperature=0.65
        )

        # ── Post-traitement ─────────────────────────────────────────────────────
        import re

        # 1. Prendre uniquement la première ligne non vide
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
        result = lines[0] if lines else raw.strip()

        # 2. Supprimer le formatage Markdown : **gras**, *italique*, __souligné__
        result = re.sub(r'\*{1,3}(.*?)\*{1,3}', r'\1', result)   # **x** / *x*
        result = re.sub(r'_{1,2}(.*?)_{1,2}',   r'\1', result)   # __x__ / _x_
        result = re.sub(r'`(.*?)`',              r'\1', result)   # `code`

        # 3. Supprimer les numéros de liste en début de chaîne (1. / 1️⃣)
        result = re.sub(r'^[\d]+[\.）\)]\s*', '', result)
        result = re.sub(r'^[①-⑳]\s*', '', result)

        # 4. Tronquer proprement si > 255 caractères
        if len(result) > 255:
            logger.warning(f"[Caption] {len(result)} chars > 255, troncature appliquée")
            result = result[:255].rsplit(' ', 1)[0] if ' ' in result[:255] else result[:255]

        result = result.strip()
        logger.info(f"[Caption] Légende finale : {len(result)} chars → {result!r}")
        return result


