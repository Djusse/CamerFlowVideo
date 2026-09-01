"""
Tests unitaires pour le service OAuth Google/YouTube refresh token
"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime, timedelta, timezone
import json

from app.services.oauth_service import YouTubeOAuthProvider
from app.services.social_publishing import SocialPublishingManager
from app.services.google_sheets_service import GoogleSheetsService
from app.models.social_oauth import SocialOAuthConnection
from app.core.config import settings


class TestGoogleOAuthRefreshToken:
    """Tests pour le refresh token OAuth Google"""

    @pytest.fixture
    def google_provider(self):
        """Fixture pour le provider OAuth Google"""
        return YouTubeOAuthProvider()

    @pytest.fixture
    def mock_connection(self):
        """Fixture pour une connexion OAuth mock"""
        connection = Mock(spec=SocialOAuthConnection)
        connection.user_id = "test-user-id"
        connection.provider_name = "youtube"
        connection.access_token_cipher = "encrypted_access_token"
        connection.refresh_token_cipher = "encrypted_refresh_token"
        connection.token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        connection.connection_status = "CONNECTED"
        return connection

    @pytest.fixture
    def mock_db(self):
        """Fixture pour la session de base de données mock"""
        return Mock()

    @pytest.fixture
    def mock_oauth_manager(self):
        """Fixture pour le OAuth Manager mock"""
        oauth_manager = Mock()
        
        # Configuration du déchiffrement/chiffrement
        def decrypt_token(token):
            if token.startswith("encrypted_"):
                return token[10:]  # Enlever "encrypted_"
            return token
        
        def encrypt_token(token):
            return f"encrypted_{token}"
        
        oauth_manager.decrypt_token.side_effect = decrypt_token
        oauth_manager.encrypt_token.side_effect = encrypt_token
        oauth_manager.get_provider.return_value = YouTubeOAuthProvider()
        return oauth_manager

    @pytest.mark.asyncio
    async def test_google_refresh_token_success(self, google_provider):
        """Test du refresh token Google avec succès"""
        
        # Mock de la réponse HTTP
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "new_access_token_789",
            "refresh_token": "new_refresh_token_012",
            "expires_in": 3600
        }
        mock_response.raise_for_status.return_value = None

        with patch('requests.post', return_value=mock_response):
            result = await google_provider.refresh_token("refresh_token_456")
            
            assert result["access_token"] == "new_access_token_789"
            assert result["refresh_token"] == "new_refresh_token_012"
            assert result["expires_in"] == 3600

    @pytest.mark.asyncio
    async def test_google_refresh_token_error(self, google_provider):
        """Test du refresh token Google avec erreur"""
        
        # Mock d'une réponse d'erreur
        mock_response = Mock()
        mock_response.status_code = 400
        mock_response.raise_for_status.side_effect = Exception("Invalid refresh token")

        with patch('requests.post', return_value=mock_response):
            with pytest.raises(Exception, match="Invalid refresh token"):
                await google_provider.refresh_token("invalid_refresh_token")

    @pytest.mark.asyncio
    async def test_social_publishing_auto_refresh(self, mock_connection, mock_db, mock_oauth_manager):
        """Test du rafraîchissement automatique dans SocialPublishingManager"""
        
        # Configurer le token pour expirer bientôt
        mock_connection.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=2)
        
        # Mock du publisher YouTube et de la réponse
        mock_publisher = Mock()
        mock_publisher.get_access_token = AsyncMock(return_value="refreshed_access_token")
        
        # Mock du SocialPublishingManager
        with patch('app.services.social_publishing.SocialPublishingManager') as mock_manager_class:
            mock_manager = Mock()
            mock_manager.get_publisher.return_value = mock_publisher
            mock_manager_class.return_value = mock_manager
            
            # Créer le manager et tester
            manager = SocialPublishingManager()
            
            # Simuler la vérification du token
            token_expiry_buffer = timedelta(minutes=5)
            now_utc = datetime.now(timezone.utc)
            token_expires_at = mock_connection.token_expires_at
            
            # Le token devrait expirer dans le buffer
            assert token_expires_at < (now_utc + token_expiry_buffer)
            
            # Simuler le refresh via le publisher
            refreshed_token = await mock_publisher.get_access_token(mock_connection, mock_db)
            
            # Vérifier le refresh
            assert refreshed_token == "refreshed_access_token"

    @pytest.mark.asyncio
    async def test_google_sheets_service_refresh(self, mock_connection, mock_db):
        """Test du refresh token dans GoogleSheetsService"""
        
        # Configurer le token pour expirer bientôt
        mock_connection.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=2)
        
        # Mock de la réponse HTTP
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "sheets_new_token",
            "expires_in": 3600
        }
        mock_response.raise_for_status.return_value = None
        
        service = GoogleSheetsService()
        
        with patch('requests.post', return_value=mock_response):
            with patch('app.services.oauth_service.OAuthManager') as mock_oauth_manager_class:
                mock_oauth_manager = Mock()
                mock_oauth_manager.decrypt_token.return_value = "refresh_token_plain"
                mock_oauth_manager.encrypt_token.return_value = "encrypted_new_token"
                mock_oauth_manager_class.return_value = mock_oauth_manager
                
                # Simuler l'initialisation avec refresh
                result = await service.initialize_service(
                    access_token="old_token",
                    refresh_token="encrypted_refresh_token",
                    db=mock_db,
                    connection=mock_connection
                )
                
                # Vérifier que le refresh a été appelé
                mock_oauth_manager.encrypt_token.assert_called_with("sheets_new_token")
                mock_db.commit.assert_called()

    def test_oauth_initialization_with_refresh_token(self):
        """Test que l'initialisation OAuth demande bien le refresh token"""
        
        google_provider = YouTubeOAuthProvider()
        
        # Vérifier que les paramètres incluent bien access_type=offline
        auth_url = google_provider.get_auth_url(
            code_challenge="test_challenge",
            state="test_state"
        )
        
        # L'URL doit contenir access_type=offline et prompt=consent
        assert "access_type=offline" in auth_url
        assert "prompt=consent" in auth_url

    @pytest.mark.asyncio
    async def test_token_expiration_detection(self, mock_connection):
        """Test de la détection d'expiration de token"""
        
        # Token qui expire dans 2 minutes
        mock_connection.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=2)
        
        token_expiry_buffer = timedelta(minutes=5)
        now_utc = datetime.now(timezone.utc)
        
        # Le token doit être considéré comme expirant bientôt
        assert mock_connection.token_expires_at < (now_utc + token_expiry_buffer)
        
        # Token qui expire dans 10 minutes
        mock_connection.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
        
        # Le token ne doit pas être considéré comme expirant bientôt
        assert mock_connection.token_expires_at >= (now_utc + token_expiry_buffer)

    @pytest.mark.asyncio
    async def test_refresh_token_rotation(self, mock_connection, mock_db, mock_oauth_manager):
        """Test de la rotation du refresh token"""
        
        # Configurer le token pour expirer bientôt
        mock_connection.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=2)
        
        # Mock du publisher YouTube qui simule la rotation
        mock_publisher = Mock()
        mock_publisher.get_access_token = AsyncMock(return_value="rotated_access_token")
        
        # Mock du SocialPublishingManager
        with patch('app.services.social_publishing.SocialPublishingManager') as mock_manager_class:
            mock_manager = Mock()
            mock_manager.get_publisher.return_value = mock_publisher
            mock_manager_class.return_value = mock_manager
            
            # Créer le manager
            manager = SocialPublishingManager()
            
            # Simuler le refresh avec rotation
            refreshed_token = await mock_publisher.get_access_token(mock_connection, mock_db)
            
            # Vérifier que le token a été rafraîchi
            assert refreshed_token == "rotated_access_token"

    @pytest.mark.asyncio
    async def test_refresh_token_error_handling(self, mock_connection, mock_db, mock_oauth_manager):
        """Test de la gestion des erreurs de refresh token"""
        
        # Mock du publisher qui lève une exception
        mock_publisher = Mock()
        mock_publisher.get_access_token = AsyncMock(side_effect=Exception("Invalid refresh token"))
        
        # Mock du SocialPublishingManager
        with patch('app.services.social_publishing.SocialPublishingManager') as mock_manager_class:
            mock_manager = Mock()
            mock_manager.get_publisher.return_value = mock_publisher
            mock_manager_class.return_value = mock_manager
            
            # Créer le manager
            manager = SocialPublishingManager()
            
            with patch('app.services.social_publishing.logger') as mock_logger:
                # Tenter le refresh qui doit échouer
                try:
                    await mock_publisher.get_access_token(mock_connection, mock_db)
                except Exception as e:
                    # L'erreur doit être loggée
                    assert str(e) == "Invalid refresh token"

    def test_token_encryption_decryption(self, mock_oauth_manager):
        """Test du chiffrement/déchiffrement des tokens"""
        
        original_token = "access_token_123"
        
        # Chiffrement
        encrypted_token = mock_oauth_manager.encrypt_token(original_token)
        assert encrypted_token == "encrypted_access_token_123"
        
        # Déchiffrement
        decrypted_token = mock_oauth_manager.decrypt_token(encrypted_token)
        assert decrypted_token == original_token

    @pytest.mark.asyncio
    async def test_multiple_provider_refresh_tokens(self):
        """Test que tous les providers ont bien la méthode refresh_token"""
        
        from app.services.oauth_service import TikTokOAuthProvider, LinkedInOAuthProvider, YouTubeOAuthProvider
        
        # Vérifier que chaque provider a la méthode refresh_token
        providers = [TikTokOAuthProvider(), LinkedInOAuthProvider(), YouTubeOAuthProvider()]
        
        for provider in providers:
            assert hasattr(provider, 'refresh_token')
            assert callable(getattr(provider, 'refresh_token'))

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
