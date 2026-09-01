import unittest
from unittest.mock import MagicMock, patch
import sys
import os

# Ajouter le répertoire parent au sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.workflow_orchestrator import workflow_orchestrator
from app.models.project import Project
from app.models.script_version import ScriptVersion
from app.models.video_version import VideoVersion
from app.models.generation_params import GenerationParams
from app.models.enums import VideoStatus, VideoFormat

class TestWorkflowOrchestratorSora(unittest.TestCase):
    def setUp(self):
        self.orchestrator = workflow_orchestrator
        self.orchestrator.video_provider = MagicMock()
        self.db = MagicMock()
        self.project_id = "test-project-123"
        self.script_version_id = "script-123"

    def test_generate_video_unvalidated_script_fails(self):
        """Vérifie que la génération vidéo retourne None si le script n'est pas validé."""
        # Setup mock script version as NOT validated
        mock_script = ScriptVersion(id=self.script_version_id, project_id=self.project_id, is_validated=False)
        self.db.query().filter().first.side_effect = [
            MagicMock(spec=Project), # For project query
            mock_script,             # For script version query
            MagicMock(spec=GenerationParams) # For params query
        ]
        
        # Test should return None as the orchestrator catches the exception internally
        result = self.orchestrator.generate_video(self.db, self.project_id, self.script_version_id)
        self.assertIsNone(result)

    def test_generate_video_validated_script_starts_sora(self):
        """Vérifie que la génération vidéo démarre correctement pour un script validé."""
        # Setup mocks
        mock_project = Project(id=self.project_id)
        mock_script = ScriptVersion(id=self.script_version_id, project_id=self.project_id, is_validated=True, content="{}")
        mock_params = GenerationParams(project_id=self.project_id, duration_target_sec=30, editorial_style="Cinematic", format=VideoFormat.LANDSCAPE_16_9)
        
        # Configuration des retours successifs de db.query().filter().first()
        self.db.query().filter().first.side_effect = [mock_project, mock_script, mock_params, None] # No previous video version
        
        # Mock du fournisseur vidéo qui retourne un job_id
        self.orchestrator.video_provider.render_video.return_value = "sora_job_test_123"
        
        # Exécution
        video_version = self.orchestrator.generate_video(self.db, self.project_id, self.script_version_id)
        
        # Vérifications
        self.assertIsNotNone(video_version)
        self.assertEqual(video_version.status, VideoStatus.PROCESSING)
        self.assertEqual(video_version.job_id, "sora_job_test_123")
        self.assertIsNone(video_version.video_url)
        self.db.add.assert_called_once()
        self.db.commit.assert_called()

if __name__ == '__main__':
    unittest.main()
