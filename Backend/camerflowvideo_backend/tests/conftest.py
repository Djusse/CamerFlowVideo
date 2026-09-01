"""
Configuration et utilitaires pour les tests de refresh tokens
"""

import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timedelta, timezone
import tempfile
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.db import get_db
from app.models.base import Base
from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.models.social_oauth import SocialOAuthConnection


# Configuration de test pour la base de données
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db_session():
    """Fixture pour une session de base de données de test"""
    
    # Créer les tables
    Base.metadata.create_all(bind=engine)
    
    # Créer une session
    session = TestingSessionLocal()
    
    try:
        yield session
    finally:
        session.close()
        # Nettoyer les tables
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def test_user(db_session):
    """Fixture pour un utilisateur de test"""
    
    user = User(
        email="test@example.com",
        name="Test User",
        hashed_password="hashed_password",
        is_active=True
    )
    
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    
    return user


@pytest.fixture
def test_refresh_token(db_session, test_user):
    """Fixture pour un refresh token de test"""
    
    token = RefreshToken(
        token="test_refresh_token_123",
        user_id=test_user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        is_revoked=False
    )
    
    db_session.add(token)
    db_session.commit()
    db_session.refresh(token)
    
    return token


@pytest.fixture
def expired_refresh_token(db_session, test_user):
    """Fixture pour un refresh token expiré"""
    
    token = RefreshToken(
        token="expired_refresh_token_456",
        user_id=test_user.id,
        expires_at=datetime.now(timezone.utc) - timedelta(days=1),
        is_revoked=False
    )
    
    db_session.add(token)
    db_session.commit()
    db_session.refresh(token)
    
    return token


@pytest.fixture
def revoked_refresh_token(db_session, test_user):
    """Fixture pour un refresh token révoqué"""
    
    token = RefreshToken(
        token="revoked_refresh_token_789",
        user_id=test_user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        is_revoked=True,
        revoked_at=datetime.now(timezone.utc)
    )
    
    db_session.add(token)
    db_session.commit()
    db_session.refresh(token)
    
    return token


@pytest.fixture
def test_social_connection(db_session, test_user):
    """Fixture pour une connexion sociale OAuth de test"""
    
    connection = SocialOAuthConnection(
        user_id=test_user.id,
        provider_name="youtube",
        provider_account_id="youtube_channel_123",
        access_token_cipher="encrypted_access_token",
        refresh_token_cipher="encrypted_refresh_token",
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        connection_status="CONNECTED"
    )
    
    db_session.add(connection)
    db_session.commit()
    db_session.refresh(connection)
    
    return connection


@pytest.fixture
def expiring_social_connection(db_session, test_user):
    """Fixture pour une connexion OAuth qui expire bientôt"""
    
    connection = SocialOAuthConnection(
        user_id=test_user.id,
        provider_name="youtube",
        provider_account_id="youtube_channel_456",
        access_token_cipher="encrypted_access_token",
        refresh_token_cipher="encrypted_refresh_token",
        token_expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),  # Expire dans 2 min
        connection_status="CONNECTED"
    )
    
    db_session.add(connection)
    db_session.commit()
    db_session.refresh(connection)
    
    return connection


@pytest.fixture
def mock_oauth_manager():
    """Mock pour l'OAuth manager"""
    
    manager = Mock()
    
    # Configuration du déchiffrement/chiffrement
    def decrypt_token(token):
        decryption_map = {
            "encrypted_access_token": "access_token_123",
            "encrypted_refresh_token": "refresh_token_456",
            "encrypted_new_token": "new_token_789"
        }
        return decryption_map.get(token, token)
    
    def encrypt_token(token):
        return f"encrypted_{token}"
    
    manager.decrypt_token.side_effect = decrypt_token
    manager.encrypt_token.side_effect = encrypt_token
    
    # Mock du provider
    mock_provider = Mock()
    manager.get_provider.return_value = mock_provider
    
    return manager


@pytest.fixture
def mock_http_response():
    """Mock pour les réponses HTTP"""
    
    response = Mock()
    response.status_code = 200
    response.json.return_value = {
        "access_token": "new_access_token",
        "refresh_token": "new_refresh_token",
        "expires_in": 3600
    }
    response.raise_for_status.return_value = None
    
    return response


# Override de la dépendance get_db pour les tests
@pytest.fixture
def override_get_db(db_session):
    """Override de get_db pour utiliser la session de test"""
    
    def _get_test_db():
        try:
            yield db_session
        finally:
            pass
    
    return _get_test_db


# Mock des variables d'environnement
@pytest.fixture(autouse=True)
def mock_env_vars(monkeypatch):
    """Mock des variables d'environnement pour les tests"""
    
    monkeypatch.setenv("SECRET_KEY", "test_secret_key")
    monkeypatch.setenv("YOUTUBE_CLIENT_ID", "test_youtube_client_id")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "test_youtube_client_secret")
    monkeypatch.setenv("TIKTOK_CLIENT_ID", "test_tiktok_client_id")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "test_tiktok_client_secret")
    monkeypatch.setenv("LINKEDIN_CLIENT_ID", "test_linkedin_client_id")
    monkeypatch.setenv("LINKEDIN_CLIENT_SECRET", "test_linkedin_client_secret")


# Utilitaires de test
class TestUtils:
    """Utilitaires pour les tests"""
    
    @staticmethod
    def create_expired_token():
        """Crée un token qui expire dans le passé"""
        return RefreshToken(
            token="expired_token",
            user_id="test_user",
            expires_at=datetime.now(timezone.utc) - timedelta(days=1),
            is_revoked=False
        )
    
    @staticmethod
    def create_valid_token():
        """Crée un token valide"""
        return RefreshToken(
            token="valid_token",
            user_id="test_user",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            is_revoked=False
        )
    
    @staticmethod
    def create_revoked_token():
        """Crée un token révoqué"""
        token = RefreshToken(
            token="revoked_token",
            user_id="test_user",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            is_revoked=False
        )
        token.revoke()
        return token
    
    @staticmethod
    def assert_token_valid(token):
        """Vérifie qu'un token est valide"""
        assert token.is_valid(), "Le token devrait être valide"
        assert not token.is_expired(), "Le token ne devrait pas être expiré"
        assert not token.is_revoked, "Le token ne devrait pas être révoqué"
    
    @staticmethod
    def assert_token_invalid(token):
        """Vérifie qu'un token est invalide"""
        assert not token.is_valid(), "Le token devrait être invalide"
    
    @staticmethod
    def create_mock_oauth_response(access_token="new_token", refresh_token="new_refresh", expires_in=3600):
        """Crée une mock response OAuth"""
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": expires_in
        }
        response.raise_for_status.return_value = None
        return response
    
    @staticmethod
    def create_mock_error_response(status_code=400, error_message="Invalid token"):
        """Crée une mock response d'erreur OAuth"""
        response = Mock()
        response.status_code = status_code
        response.raise_for_status.side_effect = Exception(error_message)
        return response


# Marqueurs personnalisés pour les tests
integration_test = pytest.mark.integration
performance_test = pytest.mark.performance
security_test = pytest.mark.security


# Configuration de pytest
def pytest_configure(config):
    """Configuration personnalisée de pytest"""
    
    config.addinivalue_line(
        "markers", "slow: marque les tests comme lents"
    )
    config.addinivalue_line(
        "markers", "integration: marque les tests d'intégration"
    )
    config.addinivalue_line(
        "markers", "performance: marque les tests de performance"
    )
    config.addinivalue_line(
        "markers", "security: marque les tests de sécurité"
    )


def pytest_collection_modifyitems(config, items):
    """Modification des items de test"""
    
    # Ajouter automatiquement le marqueur asyncio aux tests async
    for item in items:
        if asyncio.iscoroutinefunction(item.function):
            item.add_marker(pytest.mark.asyncio)


# Import asyncio pour le décorateur
import asyncio
