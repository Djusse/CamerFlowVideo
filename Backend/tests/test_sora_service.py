import unittest
import json
from unittest.mock import patch, MagicMock
import sys
import os

# Ajouter le répertoire parent au sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.video_generation.sora import SoraVideoProvider
from app.models.enums import VideoFormat

class TestSoraService(unittest.TestCase):
    def setUp(self):
        self.api_key = "test_key"
        self.provider = SoraVideoProvider(api_key=self.api_key)

    def test_construct_prompt_from_json(self):
        """Vérifie que le prompt est correctement construit à partir d'un script JSON."""
        script_data = [
            {"index": 1, "visual_description": "A futuristic city in the clouds.", "narration": "Welcome to the future."},
            {"index": 2, "visual_description": "Close up of a robot's eye blinking.", "narration": "Artificial intelligence is here."}
        ]
        script_content = json.dumps(script_data)
        params = {
            "editorial_style": "High-tech",
            "objective": "Documentary"
        }
        
        prompt = self.provider._construct_prompt(script_content, params)
        
        self.assertIn("Goal: Documentary", prompt)
        self.assertIn("Video Style: High-tech", prompt)
        self.assertIn("Scene 1: A futuristic city", prompt)
        self.assertIn("Scene 2: Close up of a robot's eye", prompt)
        self.assertIn("maintain character and environment consistency", prompt)

    def test_construct_prompt_from_text(self):
        """Vérifie le repli sur du texte brut si le JSON est invalide."""
        script_content = "Ceci est un script en texte brut qui ne contient pas de JSON."
        params = {"editorial_style": "Default", "objective": "Test"}
        
        prompt = self.provider._construct_prompt(script_content, params)
        
        self.assertIn("Goal: Test", prompt)
        self.assertIn("Ceci est un script en texte brut", prompt)

    @patch('requests.post')
    def test_render_video_real_call(self, mock_post):
        """Vérifie que render_video appelle l'API et retourne un ID."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"id": "sora_gen_mock_123"}
        mock_post.return_value = mock_response

        script_content = "Test script"
        params = {"editorial_style": "Cinematic", "objective": "Demo"}
        
        job_id = self.provider.render_video(script_content, params, VideoFormat.LANDSCAPE_16_9)
        
        self.assertEqual(job_id, "sora_gen_mock_123")
        self.assertTrue(mock_post.called)

    @patch('requests.get')
    def test_get_render_status_completed(self, mock_get):
        """Vérifie que get_render_status gère une réponse complétée de l'API."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "status": "completed",
            "progress": 100,
            "video": {"url": "http://example.com/video.mp4"}
        }
        mock_get.return_value = mock_response

        job_id = "sora_gen_mock_123"
        status = self.provider.get_render_status(job_id)
        
        self.assertEqual(status["render_id"], job_id)
        self.assertEqual(status["status"], "completed")
        self.assertEqual(status["video_url"], "http://example.com/video.mp4")

if __name__ == '__main__':
    unittest.main()
