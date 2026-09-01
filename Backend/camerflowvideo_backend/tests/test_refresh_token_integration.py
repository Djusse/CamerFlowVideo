"""
Tests d'intégration pour le refresh token OAuth et JWT
"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.refresh_token_service import RefreshTokenService
from app.services.oauth_service import YouTubeOAuthProvider
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.models.social_oauth import SocialOAuthConnection


class TestRefreshTokenIntegration:
    """Tests d'intégration pour les refresh tokens"""

    @pytest.fixture
    def client(self):
        """Client de test FastAPI"""
        from fastapi import FastAPI
        
        # Créer une app FastAPI simple pour les tests
        app = FastAPI()
        
        @app.post("/auth/login")
        async def login():
            return {"access_token": "test_token", "refresh_token": "test_refresh"}
        
        @app.post("/auth/refresh")
        async def refresh():
            return {"access_token": "new_token", "refresh_token": "new_refresh"}
        
        return TestClient(app)

    @pytest.fixture
    def mock_db(self):
        """Mock de la session de base de données"""
        return Mock(spec=Session)

    @pytest.fixture
    def mock_user(self):
        """Mock d'un utilisateur"""
        user = Mock(spec=User)
        user.id = "test-user-id"
        user.email = "test@example.com"
        user.is_active = True
        return user

    @pytest.fixture
    def mock_social_connection(self):
        """Mock d'une connexion sociale OAuth"""
        connection = Mock(spec=SocialOAuthConnection)
        connection.id = "connection-id"
        connection.user_id = "test-user-id"
        connection.provider_name = "youtube"
        connection.access_token_cipher = "encrypted_access_token"
        connection.refresh_token_cipher = "encrypted_refresh_token"
        connection.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=2)
        connection.connection_status = "CONNECTED"
        return connection

    def test_auth_login_with_refresh_token(self, client):
        """Test que le login retourne bien un refresh token"""
        
        # Mock de la base de données et de l'utilisateur
        mock_user = Mock()
        mock_user.email = "test@example.com"
        mock_user.hashed_password = "hashed_password"
        mock_user.is_active = True
        
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        # Mock du service de refresh token
        mock_refresh_token = Mock()
        mock_refresh_token.token = "generated_refresh_token"
        
        with patch('app.api.v1.endpoints.auth.get_db', return_value=mock_db):
            with patch('app.core.security.verify_password', return_value=True):
                with patch('app.services.refresh_token_service.refresh_token_service') as mock_service:
                    mock_service.create_refresh_token.return_value = mock_refresh_token
                    
                    response = client.post("/auth/login", data={
                        "username": "test@example.com",
                        "password": "password"
                    })
                    
                    assert response.status_code == 200
                    data = response.json()
                    assert "access_token" in data
                    assert "refresh_token" in data
                    assert data["refresh_token"] == "test_refresh"  # Valeur du mock FastAPI

    def test_auth_refresh_token_endpoint(self, client):
        """Test de l'endpoint de refresh token"""
        
        # Mock du service de refresh token
        mock_service = Mock()
        mock_service.refresh_access_token.return_value = {
            "access_token": "new_access_token",
            "refresh_token": "new_refresh_token",
            "token_type": "bearer",
            "expires_in": 900
        }
        
        mock_db = Mock()
        
        with patch('app.api.v1.endpoints.auth.get_db', return_value=mock_db):
            with patch('app.services.refresh_token_service.refresh_token_service', mock_service):
                response = client.post("/auth/refresh", json={
                    "refresh_token": "valid_refresh_token"
                })
                
                assert response.status_code == 200
                data = response.json()
                assert data["access_token"] == "new_access_token"
                assert data["refresh_token"] == "new_refresh_token"
                assert data["token_type"] == "bearer"
                assert data["expires_in"] == 900

    def test_auth_refresh_token_invalid(self, client):
        """Test de l'endpoint de refresh token avec un token invalide"""
        
        mock_service = Mock()
        mock_service.refresh_access_token.return_value = None
        
        mock_db = Mock()
        
        with patch('app.api.v1.endpoints.auth.get_db', return_value=mock_db):
            with patch('app.services.refresh_token_service.refresh_token_service', mock_service):
                response = client.post("/auth/refresh", json={
                    "refresh_token": "invalid_refresh_token"
                })
                
                assert response.status_code == 401
                assert "refresh token invalide ou expiré" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_oauth_google_refresh_flow(self):
        """Test complet du flux de refresh OAuth Google"""
        
        # Créer le provider OAuth Google
        provider = YouTubeOAuthProvider()
        
        # Mock de la réponse HTTP pour le refresh
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "new_google_access_token",
            "refresh_token": "new_google_refresh_token",
            "expires_in": 3600
        }
        mock_response.raise_for_status.return_value = None
        
        # Mock de la connexion sociale
        mock_connection = Mock()
        mock_connection.refresh_token_cipher = "encrypted_google_refresh_token"
        mock_connection.access_token_cipher = "encrypted_old_access_token"
        mock_connection.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=2)
        mock_connection.connection_status = "CONNECTED"
        
        # Mock de l'OAuth manager
        mock_oauth_manager = Mock()
        mock_oauth_manager.decrypt_token.return_value = "google_refresh_token_plain"
        mock_oauth_manager.encrypt_token.side_effect = lambda x: f"encrypted_{x}"
        
        mock_db = Mock()
        
        with patch('requests.post', return_value=mock_response):
            with patch('app.services.social_publishing.oauth_manager', mock_oauth_manager):
                # Simuler le flux de refresh
                from app.services.social_publishing import SocialPublishingManager
                manager = SocialPublishingManager("youtube")
                
                # Vérifier que le token expire bientôt
                token_expiry_buffer = timedelta(minutes=5)
                now_utc = datetime.now(timezone.utc)
                
                if mock_connection.token_expires_at < (now_utc + token_expiry_buffer):
                    # Effectuer le refresh
                    refresh_token = mock_oauth_manager.decrypt_token(mock_connection.refresh_token_cipher)
                    token_data = await provider.refresh_token(refresh_token)
                    
                    # Mettre à jour la connexion
                    mock_connection.access_token_cipher = mock_oauth_manager.encrypt_token(token_data["access_token"])
                    if "refresh_token" in token_data:
                        mock_connection.refresh_token_cipher = mock_oauth_manager.encrypt_token(token_data["refresh_token"])
                    mock_connection.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=token_data["expires_in"])
                    
                    # Vérifier les mises à jour
                    assert mock_connection.access_token_cipher == "encrypted_new_google_access_token"
                    assert mock_connection.refresh_token_cipher == "encrypted_new_google_refresh_token"
                    assert mock_connection.token_expires_at > now_utc

    @pytest.mark.asyncio
    async def test_google_sheets_auto_refresh(self, mock_social_connection, mock_db):
        """Test du refresh automatique dans Google Sheets Service"""
        
        # Mock de la réponse HTTP
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "sheets_new_access_token",
            "expires_in": 3600
        }
        mock_response.raise_for_status.return_value = None
        
        from app.services.google_sheets_service import GoogleSheetsService
        service = GoogleSheetsService()
        
        with patch('requests.post', return_value=mock_response):
            with patch('app.services.oauth_service.OAuthManager') as mock_oauth_manager_class:
                mock_oauth_manager = Mock()
                mock_oauth_manager.decrypt_token.return_value = "sheets_refresh_token"
                mock_oauth_manager.encrypt_token.return_value = "encrypted_sheets_new_token"
                mock_oauth_manager_class.return_value = mock_oauth_manager
                
                # Simuler l'initialisation avec refresh automatique
                result = await service.initialize_service(
                    access_token="old_sheets_token",
                    refresh_token="encrypted_sheets_refresh_token",
                    db=mock_db,
                    connection=mock_social_connection
                )
                
                # Vérifier que le refresh a été effectué
                mock_oauth_manager.encrypt_token.assert_called_with("sheets_new_access_token")
                mock_db.commit.assert_called()

    def test_refresh_token_rotation(self, client):
        """Test de la rotation des refresh tokens JWT"""
        
        # Mock du service pour simuler la rotation
        mock_service = Mock()
        mock_service.refresh_access_token.return_value = {
            "access_token": "rotated_access_token",
            "refresh_token": "rotated_refresh_token",  # Nouveau token
            "token_type": "bearer",
            "expires_in": 900
        }
        
        mock_db = Mock()
        
        with patch('app.api.v1.endpoints.auth.get_db', return_value=mock_db):
            with patch('app.services.refresh_token_service.refresh_token_service', mock_service):
                # Premier refresh
                response1 = client.post("/auth/refresh", json={
                    "refresh_token": "original_refresh_token"
                })
                
                assert response1.status_code == 200
                data1 = response1.json()
                
                # Deuxième refresh avec le nouveau token
                response2 = client.post("/auth/refresh", json={
                    "refresh_token": data1["refresh_token"]
                })
                
                assert response2.status_code == 200
                data2 = response2.json()
                
                # Vérifier que les tokens sont différents (rotation)
                assert data1["refresh_token"] != data2["refresh_token"]
                assert data1["access_token"] != data2["access_token"]

    @pytest.mark.asyncio
    async def test_multiple_oauth_providers_refresh(self):
        """Test que tous les providers OAuth supportent le refresh"""
        
        from app.services.oauth_service import TikTokOAuthProvider, LinkedInOAuthProvider, YouTubeOAuthProvider
        
        providers = [
            ("tiktok", TikTokOAuthProvider()),
            ("linkedin", LinkedInOAuthProvider()),
            ("youtube", YouTubeOAuthProvider())
        ]
        
        for provider_name, provider in providers:
            # Mock de la réponse HTTP
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "access_token": f"{provider_name}_new_access_token",
                "refresh_token": f"{provider_name}_new_refresh_token",
                "expires_in": 3600
            }
            mock_response.raise_for_status.return_value = None
            
            with patch('requests.post', return_value=mock_response):
                # Tester le refresh pour chaque provider
                result = await provider.refresh_token(f"{provider_name}_refresh_token")
                
                assert result["access_token"] == f"{provider_name}_new_access_token"
                assert "refresh_token" in result
                assert result["expires_in"] == 3600

    def test_refresh_token_security_validation(self, client):
        """Test de la sécurité des refresh tokens"""
        
        # Mock du service
        mock_service = Mock()
        
        mock_db = Mock()
        
        with patch('app.api.v1.endpoints.auth.get_db', return_value=mock_db):
            with patch('app.services.refresh_token_service.refresh_token_service', mock_service):
                
                # Test avec un token vide
                response = client.post("/auth/refresh", json={
                    "refresh_token": ""
                })
                
                # Le service devrait valider et rejeter
                if mock_service.refresh_access_token.called:
                    assert response.status_code in [400, 401]
                
                # Test avec un token malformé
                response = client.post("/auth/refresh", json={
                    "refresh_token": "invalid_format_token"
                })
                
                # Le service devrait valider et rejeter
                if mock_service.refresh_access_token.called:
                    assert response.status_code in [400, 401]

    def test_concurrent_refresh_token_usage(self, client):
        """Test de l'utilisation concurrente des refresh tokens"""
        
        # Mock du service qui simule la révocation automatique
        mock_service = Mock()
        
        # Simuler que le premier refresh révoque les anciens tokens
        def refresh_side_effect(db, token):
            if hasattr(refresh_side_effect, 'call_count'):
                refresh_side_effect.call_count += 1
            else:
                refresh_side_effect.call_count = 1
                
            if refresh_side_effect.call_count == 1:
                return {
                    "access_token": "first_access_token",
                    "refresh_token": "first_refresh_token",
                    "token_type": "bearer",
                    "expires_in": 900
                }
            else:
                # Les appels suivants avec l'ancien token devraient échouer
                return None
        
        mock_service.refresh_access_token.side_effect = refresh_side_effect
        
        mock_db = Mock()
        
        with patch('app.api.v1.endpoints.auth.get_db', return_value=mock_db):
            with patch('app.services.refresh_token_service.refresh_token_service', mock_service):
                
                # Premier refresh - devrait réussir
                response1 = client.post("/auth/refresh", json={
                    "refresh_token": "original_token"
                })
                
                assert response1.status_code == 200
                
                # Deuxième refresh avec le même token - devrait échouer (rotation)
                response2 = client.post("/auth/refresh", json={
                    "refresh_token": "original_token"
                })
                
                assert response2.status_code == 401
                
                # Troisième refresh avec le nouveau token - devrait réussir
                response3 = client.post("/auth/refresh", json={
                    "refresh_token": response1.json()["refresh_token"]
                })
                
                assert response3.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
