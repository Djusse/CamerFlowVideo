"""
Tests unitaires pour le service de refresh token JWT utilisateur
"""

import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timedelta, timezone
import secrets

from app.services.refresh_token_service import RefreshTokenService
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.core.config import settings


class TestRefreshTokenService:
    """Tests pour le service de refresh token JWT"""

    @pytest.fixture
    def service(self):
        """Fixture pour le RefreshTokenService"""
        return RefreshTokenService()

    @pytest.fixture
    def mock_user(self):
        """Fixture pour un utilisateur mock"""
        user = Mock(spec=User)
        user.id = "test-user-id"
        user.email = "test@example.com"
        user.is_active = True
        return user

    @pytest.fixture
    def mock_db(self):
        """Fixture pour la session de base de données mock"""
        return Mock()

    @pytest.fixture
    def mock_refresh_token(self):
        """Fixture pour un refresh token mock"""
        token = Mock(spec=RefreshToken)
        token.id = "token-id"
        token.token = "test_refresh_token"
        token.user_id = "test-user-id"
        token.expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        token.is_revoked = False
        token.created_at = datetime.now(timezone.utc)
        token.revoked_at = None
        return token

    def test_generate_refresh_token(self, service):
        """Test de la génération d'un refresh token"""
        
        token = service.generate_refresh_token()
        
        assert isinstance(token, str)
        assert len(token) > 30  # token_urlsafe génère des tokens de 43+ caractères
        # token_urlsafe peut contenir des tirets et underscores, pas seulement alphanumérique
        assert any(c.isalnum() or c in '-_' for c in token)  # Caractères valides URL-safe

    def test_create_refresh_token(self, service, mock_user, mock_db):
        """Test de la création d'un refresh token"""
        
        # Mock des méthodes de base de données
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        # Mock de la révocation des tokens existants
        with patch.object(service, 'revoke_user_tokens') as mock_revoke:
            with patch('secrets.token_urlsafe', return_value='test_token'):
                token = service.create_refresh_token(mock_db, mock_user)
                
                # Vérifier que le token a été créé
                assert token.token == 'test_token'
                assert token.user_id == mock_user.id
                assert token.expires_at > datetime.now(timezone.utc)
                assert not token.is_revoked
                
                # Vérifier que les anciens tokens ont été révoqués
                mock_revoke.assert_called_once_with(mock_db, mock_user.id)
                
                # Vérifier les appels DB
                mock_db.add.assert_called_once_with(token)
                mock_db.commit.assert_called_once()
                mock_db.refresh.assert_called_once_with(token)

    def test_get_valid_refresh_token_success(self, service, mock_db, mock_refresh_token):
        """Test de la récupération d'un refresh token valide"""
        
        # Mock de la requête DB
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = mock_refresh_token
        mock_db.query.return_value = mock_query
        
        # Mock des méthodes de validation
        mock_refresh_token.is_valid.return_value = True
        
        result = service.get_valid_refresh_token(mock_db, "test_refresh_token")
        
        assert result == mock_refresh_token
        mock_db.query.assert_called_once_with(RefreshToken)
        mock_query.filter.assert_called_once()
        mock_refresh_token.is_valid.assert_called_once()

    def test_get_valid_refresh_token_not_found(self, service, mock_db):
        """Test de la récupération d'un refresh token inexistant"""
        
        # Mock de la requête DB qui ne retourne rien
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = None
        mock_db.query.return_value = mock_query
        
        result = service.get_valid_refresh_token(mock_db, "nonexistent_token")
        
        assert result is None

    def test_get_valid_refresh_token_invalid(self, service, mock_db, mock_refresh_token):
        """Test de la récupération d'un refresh token invalide"""
        
        # Mock de la requête DB
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = mock_refresh_token
        mock_db.query.return_value = mock_query
        
        # Mock du token comme invalide
        mock_refresh_token.is_valid.return_value = False
        
        result = service.get_valid_refresh_token(mock_db, "invalid_token")
        
        assert result is None

    def test_revoke_user_tokens(self, service, mock_db):
        """Test de la révocation de tous les tokens d'un utilisateur"""
        
        # Mock des tokens à révoquer
        token1 = Mock()
        token2 = Mock()
        mock_tokens = [token1, token2]
        
        mock_query = Mock()
        mock_query.filter.return_value.all.return_value = mock_tokens
        mock_db.query.return_value = mock_query
        
        service.revoke_user_tokens(mock_db, "user-id")
        
        # Vérifier que chaque token a été révoqué
        token1.revoke.assert_called_once()
        token2.revoke.assert_called_once()
        
        # Vérifier que la base a été mise à jour
        mock_db.commit.assert_called_once()

    def test_revoke_token_success(self, service, mock_db, mock_refresh_token):
        """Test de la révocation d'un token spécifique"""
        
        # Mock de get_valid_refresh_token
        with patch.object(service, 'get_valid_refresh_token', return_value=mock_refresh_token):
            result = service.revoke_token(mock_db, "test_token")
            
            assert result is True
            mock_refresh_token.revoke.assert_called_once()
            mock_db.commit.assert_called_once()

    def test_revoke_token_not_found(self, service, mock_db):
        """Test de la révocation d'un token inexistant"""
        
        # Mock de get_valid_refresh_token qui retourne None
        with patch.object(service, 'get_valid_refresh_token', return_value=None):
            result = service.revoke_token(mock_db, "nonexistent_token")
            
            assert result is False

    def test_refresh_access_token_success(self, service, mock_db, mock_user, mock_refresh_token):
        """Test du rafraîchissement d'un access token"""
        
        # Mock de get_valid_refresh_token
        with patch.object(service, 'get_valid_refresh_token', return_value=mock_refresh_token):
            # Mock de la création du nouveau refresh token
            with patch.object(service, 'create_refresh_token') as mock_create:
                new_token = Mock()
                new_token.token = "new_refresh_token"
                mock_create.return_value = new_token
                
                # Mock de create_access_token
                with patch('app.services.refresh_token_service.create_access_token', return_value="new_access_token"):
                    result = service.refresh_access_token(mock_db, "old_refresh_token")
                    
                    assert result is not None
                    assert result["access_token"] == "new_access_token"
                    assert result["refresh_token"] == "new_refresh_token"
                    assert result["token_type"] == "bearer"
                    assert result["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    def test_refresh_access_token_invalid_token(self, service, mock_db):
        """Test du rafraîchissement avec un token invalide"""
        
        # Mock de get_valid_refresh_token qui retourne None
        with patch.object(service, 'get_valid_refresh_token', return_value=None):
            result = service.refresh_access_token(mock_db, "invalid_token")
            
            assert result is None

    def test_refresh_access_token_inactive_user(self, service, mock_db, mock_refresh_token):
        """Test du rafraîchissement avec un utilisateur inactif"""
        
        # Configurer l'utilisateur comme inactif
        mock_refresh_token.user.is_active = False
        
        with patch.object(service, 'get_valid_refresh_token', return_value=mock_refresh_token):
            result = service.refresh_access_token(mock_db, "test_token")
            
            assert result is None

    def test_cleanup_expired_tokens(self, service, mock_db):
        """Test du nettoyage des tokens expirés"""
        
        # Mock des tokens expirés
        expired_token1 = Mock()
        expired_token2 = Mock()
        expired_tokens = [expired_token1, expired_token2]
        
        mock_query = Mock()
        mock_query.filter.return_value.all.return_value = expired_tokens
        mock_db.query.return_value = mock_query
        
        result = service.cleanup_expired_tokens(mock_db)
        
        assert result == 2  # Nombre de tokens supprimés
        
        # Vérifier que chaque token a été supprimé
        mock_db.delete.assert_any_call(expired_token1)
        mock_db.delete.assert_any_call(expired_token2)
        
        # Vérifier que la base a été mise à jour
        assert mock_db.delete.call_count == 2
        mock_db.commit.assert_called_once()


class TestRefreshTokenModel:
    """Tests pour le modèle RefreshToken"""

    @pytest.fixture
    def refresh_token(self):
        """Fixture pour un RefreshToken"""
        return RefreshToken(
            token="test_token",
            user_id="user-id",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7)
        )

    def test_is_expired_false(self, refresh_token):
        """Test qu'un token non expiré n'est pas considéré comme expiré"""
        
        # Token qui expire dans 7 jours
        assert not refresh_token.is_expired()

    def test_is_expired_true(self, refresh_token):
        """Test qu'un token expiré est bien détecté"""
        
        # Token qui expire dans le passé
        refresh_token.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        assert refresh_token.is_expired()

    def test_revoke_token(self, refresh_token):
        """Test de la révocation d'un token"""
        
        assert not refresh_token.is_revoked
        assert refresh_token.revoked_at is None
        
        refresh_token.revoke()
        
        assert refresh_token.is_revoked
        assert refresh_token.revoked_at is not None
        assert refresh_token.revoked_at >= datetime.now(timezone.utc) - timedelta(seconds=1)

    def test_is_valid_true(self, refresh_token):
        """Test qu'un token valide est bien détecté"""
        
        # Token non expiré et non révoqué
        assert refresh_token.is_valid()

    def test_is_valid_expired(self, refresh_token):
        """Test qu'un token expiré n'est pas valide"""
        
        refresh_token.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        assert not refresh_token.is_valid()

    def test_is_valid_revoked(self, refresh_token):
        """Test qu'un token révoqué n'est pas valide"""
        
        refresh_token.revoke()
        assert not refresh_token.is_valid()

    def test_is_valid_both_invalid(self, refresh_token):
        """Test qu'un token expiré ET révoqué n'est pas valide"""
        
        refresh_token.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        refresh_token.revoke()
        assert not refresh_token.is_valid()

    def test_repr(self, refresh_token):
        """Test de la représentation textuelle du token"""
        
        repr_str = repr(refresh_token)
        
        assert "RefreshToken" in repr_str
        assert refresh_token.token[:20] in repr_str
        assert refresh_token.user_id in repr_str
        assert str(refresh_token.expires_at) in repr_str


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
