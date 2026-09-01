"""
Tests de performance pour les refresh tokens
"""

import pytest
import asyncio
import time
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime, timedelta, timezone

from app.services.refresh_token_service import RefreshTokenService
from app.services.oauth_service import GoogleOAuthProvider
from app.services.social_publishing import SocialPublishingManager


class TestRefreshTokenPerformance:
    """Tests de performance pour les refresh tokens"""

    @pytest.fixture
    def service(self):
        """Fixture pour le RefreshTokenService"""
        return RefreshTokenService()

    @pytest.fixture
    def mock_db(self):
        """Mock de la base de données"""
        return Mock()

    def test_refresh_token_generation_performance(self, service):
        """Test de performance de génération des refresh tokens"""
        
        # Mesurer le temps de génération de 1000 tokens
        start_time = time.time()
        
        for _ in range(1000):
            token = service.generate_refresh_token()
            assert len(token) > 30
        
        end_time = time.time()
        duration = end_time - start_time
        
        # La génération doit être rapide (< 1 seconde pour 1000 tokens)
        assert duration < 1.0, f"Génération trop lente: {duration:.3f}s"

    @pytest.mark.asyncio
    async def test_oauth_refresh_performance(self):
        """Test de performance du refresh OAuth"""
        
        provider = GoogleOAuthProvider()
        
        # Mock de la réponse HTTP
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "new_access_token",
            "expires_in": 3600
        }
        mock_response.raise_for_status.return_value = None
        
        # Mesurer le temps de 100 refreshs
        start_time = time.time()
        
        with patch('requests.post', return_value=mock_response):
            tasks = []
            for i in range(100):
                task = provider.refresh_token(f"refresh_token_{i}")
                tasks.append(task)
            
            results = await asyncio.gather(*tasks)
            assert len(results) == 100
        
        end_time = time.time()
        duration = end_time - start_time
        
        # 100 refreshs doivent prendre < 5 secondes
        assert duration < 5.0, f"Refresh OAuth trop lent: {duration:.3f}s"

    @pytest.mark.asyncio
    async def test_concurrent_refresh_token_usage(self, service, mock_db):
        """Test de performance avec usage concurrent des refresh tokens"""
        
        # Mock de la base de données
        mock_token = Mock()
        mock_token.user_id = "user-id"
        mock_token.is_valid.return_value = True
        mock_token.user = Mock()
        mock_token.user.is_active = True
        
        mock_db.query.return_value.filter.return_value.first.return_value = mock_token
        
        # Mock de create_access_token
        with patch('app.services.refresh_token_service.create_access_token', return_value="access_token"):
            # Mesurer le temps de 100 refreshs concurrents
            start_time = time.time()
            
            tasks = []
            for i in range(100):
                task = service.refresh_access_token(mock_db, f"token_{i}")
                tasks.append(task)
            
            results = await asyncio.gather(*tasks)
            assert len(results) == 100
            assert all(result is not None for result in results)
        
        end_time = time.time()
        duration = end_time - start_time
        
        # 100 refreshs concurrents doivent prendre < 2 secondes
        assert duration < 2.0, f"Refresh concurrent trop lent: {duration:.3f}s"

    @pytest.mark.asyncio
    @performance_test
    def test_bulk_token_cleanup_performance(self, service, mock_db):
        """Test de performance du nettoyage en masse des tokens"""
        
        # Mock de 10000 tokens expirés
        expired_tokens = [Mock() for _ in range(10000)]
        
        mock_query = Mock()
        mock_query.filter.return_value.all.return_value = expired_tokens
        mock_db.query.return_value = mock_query
        
        # Mesurer le temps de nettoyage
        start_time = time.time()
        
        count = service.cleanup_expired_tokens(mock_db)
        
        end_time = time.time()
        duration = end_time - start_time
        
        assert count == 10000
        assert mock_db.delete.call_count == 10000
        
        # Le nettoyage de 10000 tokens doit prendre < 1 seconde
        assert duration < 1.0, f"Nettoyage trop lent: {duration:.3f}s"

    def test_token_validation_performance(self, service):
        """Test de performance de validation des tokens"""
        
        # Créer un token valide et un token expiré
        valid_token = Mock()
        valid_token.expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        valid_token.is_revoked = False
        
        expired_token = Mock()
        expired_token.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        expired_token.is_revoked = False
        
        revoked_token = Mock()
        revoked_token.expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        revoked_token.is_revoked = True
        
        tokens = [valid_token, expired_token, revoked_token] * 1000
        
        # Mesurer le temps de validation
        start_time = time.time()
        
        for token in tokens:
            # Simuler la validation
            is_valid = (
                datetime.now(timezone.utc) < token.expires_at and 
                not token.is_revoked
            )
        
        end_time = time.time()
        duration = end_time - start_time
        
        # 3000 validations doivent prendre < 0.1 seconde
        assert duration < 0.1, f"Validation trop lente: {duration:.3f}s"

    @pytest.mark.asyncio
    async def test_memory_usage_during_refresh(self, service, mock_db):
        """Test de l'utilisation mémoire pendant les refreshs"""
        
        import psutil
        import os
        
        # Obtenir le processus actuel
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # Mock pour le refresh
        mock_token = Mock()
        mock_token.user_id = "user-id"
        mock_token.is_valid.return_value = True
        mock_token.user = Mock()
        mock_token.user.is_active = True
        
        mock_db.query.return_value.filter.return_value.first.return_value = mock_token
        
        with patch('app.services.refresh_token_service.create_access_token', return_value="access_token"):
            # Effectuer 1000 refreshs
            for i in range(1000):
                await service.refresh_access_token(mock_db, f"token_{i}")
        
        final_memory = process.memory_info().rss
        memory_increase = final_memory - initial_memory
        
        # L'augmentation de mémoire doit être < 50MB
        assert memory_increase < 50 * 1024 * 1024, f"Fuite mémoire: {memory_increase / 1024 / 1024:.1f}MB"

    @pytest.mark.asyncio
    async def test_social_publishing_refresh_under_load(self):
        """Test du refresh OAuth sous charge"""
        
        # Mock de la connexion sociale
        mock_connection = Mock()
        mock_connection.refresh_token_cipher = "encrypted_refresh_token"
        mock_connection.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=2)
        mock_connection.connection_status = "CONNECTED"
        
        # Mock du provider OAuth
        mock_provider = Mock()
        mock_provider.refresh_token = AsyncMock(return_value={
            "access_token": "new_access_token",
            "expires_in": 3600
        })
        
        # Mock de l'OAuth manager
        mock_oauth_manager = Mock()
        mock_oauth_manager.decrypt_token.return_value = "refresh_token_plain"
        mock_oauth_manager.encrypt_token.return_value = "encrypted_new_token"
        mock_oauth_manager.get_provider.return_value = mock_provider
        
        mock_db = Mock()
        
        # Mesurer le temps de 100 refreshs concurrents
        start_time = time.time()
        
        with patch('app.services.social_publishing.oauth_manager', mock_oauth_manager):
            tasks = []
            for i in range(100):
                manager = SocialPublishingManager("youtube")
                
                # Simuler la vérification et le refresh
                if mock_connection.token_expires_at < datetime.now(timezone.utc) + timedelta(minutes=5):
                    task = mock_provider.refresh_token("refresh_token_plain")
                    tasks.append(task)
            
            results = await asyncio.gather(*tasks)
            assert len(results) == 100
        
        end_time = time.time()
        duration = end_time - start_time
        
        # 100 refreshs concurrents doivent prendre < 3 secondes
        assert duration < 3.0, f"Refresh sous charge trop lent: {duration:.3f}s"

    def test_token_storage_performance(self, service, mock_db):
        """Test de performance du stockage des tokens"""
        
        mock_user = Mock()
        mock_user.id = "user-id"
        
        # Mock de la base de données pour le stockage
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        # Mesurer le temps de création de 1000 tokens
        start_time = time.time()
        
        with patch.object(service, 'revoke_user_tokens'):
            with patch('secrets.token_urlsafe', return_value='test_token'):
                for i in range(1000):
                    token = service.create_refresh_token(mock_db, mock_user)
                    assert token.token == 'test_token'
        
        end_time = time.time()
        duration = end_time - start_time
        
        # 1000 créations doivent prendre < 2 secondes
        assert duration < 2.0, f"Stockage trop lent: {duration:.3f}s"
        
        # Vérifier les appels DB
        assert mock_db.add.call_count == 1000
        assert mock_db.commit.call_count == 1000
        assert mock_db.refresh.call_count == 1000


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
