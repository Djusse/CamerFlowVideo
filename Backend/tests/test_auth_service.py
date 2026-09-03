import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch
from jose import jwt, JWTError
from sqlalchemy.orm import Session
from app.services.auth_service import AuthService, auth_service
from app.models.user import User
from app.core.config import settings


class TestAuthService:
    """Tests unitaires pour le service d'authentification"""
    
    def setup_method(self):
        """Initialisation avant chaque test"""
        self.auth_service = AuthService()
        self.test_email = "test@example.com"
        self.test_password = "Password123!"
        self.test_hashed_password = self.auth_service.get_password_hash(self.test_password)
        
    def test_get_password_hash(self):
        """Test la génération de hachage de mot de passe"""
        password = "test_password"
        hashed = self.auth_service.get_password_hash(password)
        
        # Vérifie que le hachage est différent du mot de passe
        assert hashed != password
        # Vérifie que le hachage contient les marqueurs bcrypt
        assert hashed.startswith("$2b$")
        # Vérifie que le hachage est consistent pour le même mot de passe
        hashed2 = self.auth_service.get_password_hash(password)
        assert hashed != hashed2  # bcrypt génère des hachages différents
        
    def test_verify_password_success(self):
        """Test la vérification réussie d'un mot de passe"""
        password = "test_password"
        hashed = self.auth_service.get_password_hash(password)
        
        result = self.auth_service.verify_password(password, hashed)
        assert result is True
        
    def test_verify_password_failure(self):
        """Test l'échec de vérification d'un mot de passe incorrect"""
        password = "test_password"
        wrong_password = "wrong_password"
        hashed = self.auth_service.get_password_hash(password)
        
        result = self.auth_service.verify_password(wrong_password, hashed)
        assert result is False
        
    @patch('app.core.security.verify_password')
    def test_verify_password_exception(self, mock_verify):
        """Test la gestion d'exception lors de la vérification"""
        mock_verify.side_effect = Exception("Hash error")
        
        result = self.auth_service.verify_password("password", "invalid_hash")
        assert result is False
        
    def test_authenticate_success(self):
        """Test l'authentification réussie"""
        # Mock de la base de données et de l'utilisateur
        mock_db = Mock(spec=Session)
        mock_user = Mock(spec=User)
        mock_user.hashed_password = self.test_hashed_password
        
        mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        result = self.auth_service.authenticate(mock_db, self.test_email, self.test_password)
        
        assert result == mock_user
        mock_db.query.assert_called_once_with(User)
        # filter() reçoit un BinaryExpression SQLAlchemy - on vérifie seulement que c'est appelé
        mock_db.query.return_value.filter.assert_called_once()
        
    def test_authenticate_user_not_found(self):
        """Test l'échec d'authentification quand l'utilisateur n'existe pas"""
        mock_db = Mock(spec=Session)
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        result = self.auth_service.authenticate(mock_db, self.test_email, self.test_password)
        
        assert result is None
        
    def test_authenticate_wrong_password(self):
        """Test l'échec d'authentification avec mauvais mot de passe"""
        mock_db = Mock(spec=Session)
        mock_user = Mock(spec=User)
        mock_user.hashed_password = self.test_hashed_password
        
        mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        result = self.auth_service.authenticate(mock_db, self.test_email, "wrong_password")
        
        assert result is None
        
    def test_issue_token_default_expiration(self):
        """Test la génération de token avec expiration par défaut"""
        data = {"sub": self.test_email}
        token = self.auth_service.issue_token(data)
        
        # Vérifie que le token est une chaîne non vide
        assert isinstance(token, str)
        assert len(token) > 0
        
        # Vérifie la validité du token
        payload = jwt.decode(token, self.auth_service.secret_key, algorithms=[self.auth_service.algorithm])
        assert payload["sub"] == self.test_email
        assert "exp" in payload
        
        # Vérifie que l'expiration est correcte (environ 30 minutes)
        exp_timestamp = payload["exp"]
        current_timestamp = datetime.now(timezone.utc).timestamp()
        expected_exp = current_timestamp + (self.auth_service.access_token_expire_minutes * 60)
        assert abs(exp_timestamp - expected_exp) < 60  # Tolérance de 60 secondes
        
    def test_issue_token_custom_expiration(self):
        """Test la génération de token avec expiration personnalisée"""
        data = {"sub": self.test_email}
        custom_delta = timedelta(hours=2)
        token = self.auth_service.issue_token(data, custom_delta)
        
        # Vérifie la validité du token
        payload = jwt.decode(token, self.auth_service.secret_key, algorithms=[self.auth_service.algorithm])
        assert payload["sub"] == self.test_email
        
        # Vérifie que l'expiration personnalisée est correcte
        exp_timestamp = payload["exp"]
        current_timestamp = datetime.now(timezone.utc).timestamp()
        expected_exp = current_timestamp + (2 * 60 * 60)  # 2 heures
        assert abs(exp_timestamp - expected_exp) < 60
        
    def test_verify_token_success(self):
        """Test la vérification réussie d'un token valide"""
        data = {"sub": self.test_email}
        token = self.auth_service.issue_token(data)
        
        result = self.auth_service.verify_token(token)
        
        assert result == self.test_email
        
    def test_verify_token_invalid(self):
        """Test la vérification d'un token invalide"""
        invalid_token = "invalid.token.here"
        
        result = self.auth_service.verify_token(invalid_token)
        
        assert result is None
        
    def test_verify_token_expired(self):
        """Test la vérification d'un token expiré"""
        # Crée un token expiré
        data = {"sub": self.test_email, "exp": datetime.now(timezone.utc) - timedelta(hours=1)}
        expired_token = jwt.encode(data, self.auth_service.secret_key, algorithm=self.auth_service.algorithm)
        
        result = self.auth_service.verify_token(expired_token)
        
        assert result is None
        
    def test_verify_token_no_subject(self):
        """Test la vérification d'un token sans sujet (sub)"""
        data = {"exp": datetime.now(timezone.utc) + timedelta(hours=1)}
        token = jwt.encode(data, self.auth_service.secret_key, algorithm=self.auth_service.algorithm)
        
        result = self.auth_service.verify_token(token)
        
        assert result is None
        
    @patch('app.services.auth_service.jwt.decode')
    def test_verify_token_jwt_error(self, mock_decode):
        """Test la gestion d'exception JWT lors de la vérification"""
        mock_decode.side_effect = JWTError("Invalid token")
        
        result = self.auth_service.verify_token("invalid_token")
        
        assert result is None
        
    def test_singleton_auth_service(self):
        """Test que le service d'authentification est un singleton"""
        service1 = AuthService()
        service2 = AuthService()
        
        # Vérifie que les instances ont les mêmes configurations
        assert service1.secret_key == service2.secret_key
        assert service1.algorithm == service2.algorithm
        assert service1.access_token_expire_minutes == service2.access_token_expire_minutes
        
    def test_token_contains_expected_claims(self):
        """Test que le token contient les claims attendus"""
        data = {"sub": self.test_email, "role": "user"}
        token = self.auth_service.issue_token(data)
        
        payload = jwt.decode(token, self.auth_service.secret_key, algorithms=[self.auth_service.algorithm])
        
        assert payload["sub"] == self.test_email
        assert payload["role"] == "user"
        assert "exp" in payload
        assert "iat" not in payload  # issued_at n'est pas ajouté automatiquement
        
    def test_multiple_tokens_same_user(self):
        """Test la génération de multiples tokens pour le même utilisateur"""
        import time
        data = {"sub": self.test_email}
        token1 = self.auth_service.issue_token(data)
        time.sleep(1.01)
        token2 = self.auth_service.issue_token(data)
        
        # Les tokens doivent être différents (timestamp d'expiration différent)
        assert token1 != token2
        
        # Mais les deux doivent être valides
        assert self.auth_service.verify_token(token1) == self.test_email
        assert self.auth_service.verify_token(token2) == self.test_email


class TestAuthServiceIntegration:
    """Tests d'intégration pour AuthService"""
    
    def test_full_auth_flow(self):
        """Test le flux d'authentification complet"""
        auth_service = AuthService()
        mock_db = Mock(spec=Session)
        mock_user = Mock(spec=User)
        mock_user.email = "test@example.com"
        
        # Simule l'enregistrement (création de l'utilisateur)
        password = "SecurePassword123!"
        hashed_password = auth_service.get_password_hash(password)
        mock_user.hashed_password = hashed_password
        
        # Simule la connexion
        mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        # Test de l'authentification
        authenticated_user = auth_service.authenticate(mock_db, "test@example.com", password)
        assert authenticated_user == mock_user
        
        # Test de la génération de token
        token_data = {"sub": authenticated_user.email}
        token = auth_service.issue_token(token_data)
        assert token is not None
        
        # Test de la vérification du token
        verified_email = auth_service.verify_token(token)
        assert verified_email == "test@example.com"
