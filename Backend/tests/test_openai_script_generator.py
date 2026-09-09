import unittest
from unittest.mock import patch, MagicMock
import asyncio
import os
import sys

# Ajouter le répertoire racine au sys.path pour les imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.script_generation.openai import OpenAIScriptGenerator

class TestOpenAIScriptGenerator(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Configurations initiales pour chaque test
        self.api_key = "test_fake_api_key_123"
        self.generator = OpenAIScriptGenerator(api_key=self.api_key, model_name="gpt-4o-mini")
        self.source_text = "Ceci est un document source traitant de l'impact de l'IA sur la santé."
        self.generation_params = {
            "duration_target_sec": 30,
            "editorial_style": "éducatif",
            "objective": "informer"
        }

    @patch('app.services.script_generation.openai.requests.post')
    async def test_generate_script_success(self, mock_post):
        """Teste une génération de script réussie où OpenAI répond correctement."""
        
        # 1. Préparation du Mock (la fausse réponse de l'API)
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        
        # Faux script JSON retourné par OpenAI
        expected_json_script = '''[
            {"index": 1, "title": "Introduction", "narration": "L'IA transforme la santé", "visual_description": "Images d'un hôpital moderne"}
        ]'''
        
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": expected_json_script
                    }
                }
            ]
        }
        mock_post.return_value = mock_response

        # 2. Exécution de la fonction que l'on teste
        result = await self.generator.generate_script(self.source_text, self.generation_params)

        # 3. Vérifications (Assertions)
        # Vérifie que le contenu retourné correspond bien au JSON parsé
        import json
        self.assertEqual(json.loads(result), json.loads(expected_json_script))
        
        # Vérifie que la requête HTTP a bien été envoyée 1 fois
        mock_post.assert_called_once()
        
        # Vérifie les différents paramètres qui ont été envoyés à requests.post()
        called_args, called_kwargs = mock_post.call_args
        self.assertEqual(called_kwargs['headers']['Authorization'], f"Bearer {self.api_key}")
        self.assertEqual(called_kwargs['json']['model'], "gpt-4o-mini")
        self.assertEqual(called_kwargs['json']['temperature'], 0.7)
        self.assertIn(self.source_text[:12000], called_kwargs['json']['messages'][1]['content'])

    @patch('app.services.script_generation.openai.requests.post')
    async def test_generate_script_cleans_markdown(self, mock_post):
        """Teste si la fonction nettoie bien les balises markdown ```json ajoutées parfois par OpenAI."""
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        
        # Simule qu'OpenAI retourne du JSON encadré par du markdown
        fake_content_with_markdown = '''```json\n[{"index": 1, "title": "Test"}]\n```'''
        mock_response.json.return_value = {"choices": [{"message": {"content": fake_content_with_markdown}}]}
        mock_post.return_value = mock_response

        result = await self.generator.generate_script(self.source_text, self.generation_params)

        # Vérifie que les balises ```json ont bien été retirées pour éviter les Crashs avec json.loads
        self.assertEqual(result, '[{"index": 1, "title": "Test"}]')

    @patch('app.services.script_generation.openai.requests.post')
    async def test_generate_script_http_error(self, mock_post):
        """Teste comment le code réagit si l'API d'OpenAI tombe en panne ou rejette la clé (Erreur HTTP)."""
        import requests
        mock_response = MagicMock()
        # On force la méthode raise_for_status à déclencher une exception (ex: mauvaise clé api)
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("401 Client Error: Unauthorized")
        mock_post.return_value = mock_response

        # Vérifie que l'exception remonte bien jusqu'à l'appelant
        with self.assertRaises(requests.exceptions.HTTPError):
            await self.generator.generate_script(self.source_text, self.generation_params)

if __name__ == '__main__':
    unittest.main()
