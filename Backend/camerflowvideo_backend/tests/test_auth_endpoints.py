import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.core.db import get_db, Base
from app.models.user import User
from app.schemas.user import UserCreate


# Base de données de test
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    """Override de la dépendance de base de données pour les tests"""
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="module")
def client():
    """Fixture pour le client de test"""
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def test_user_data():
    """Fixture pour les données de test utilisateur"""
    return {
        "email": "test@example.com",
        "name": "Test User",
        "password": "testpassword123",
        "role": "user"
    }


class TestAuthEndpoints:
    """Tests d'intégration pour les endpoints d'authentification"""
    
    def test_register_user_success(self, client, test_user_data):
        """Test l'enregistrement réussi d'un utilisateur"""
        response = client.post("/auth/register", json=test_user_data)
        
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == test_user_data["email"]
        assert data["name"] == test_user_data["name"]
        assert data["role"] == test_user_data["role"]
        assert "id" in data
        assert "hashed_password" not in data  # Ne doit pas être exposé
        
    def test_register_duplicate_email(self, client, test_user_data):
        """Test l'enregistrement avec un email déjà existant"""
        # Premier enregistrement
        client.post("/auth/register", json=test_user_data)
        
        # Deuxième enregistrement avec même email
        response = client.post("/auth/register", json=test_user_data)
        
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()
        
    def test_register_invalid_email(self, client, test_user_data):
        """Test l'enregistrement avec un email invalide"""
        test_user_data["email"] = "invalid-email"
        
        response = client.post("/auth/register", json=test_user_data)
        
        assert response.status_code == 422  # Validation error
        
    def test_register_short_password(self, client, test_user_data):
        """Test l'enregistrement avec un mot de passe trop court"""
        test_user_data["password"] = "123"
        
        response = client.post("/auth/register", json=test_user_data)
        
        assert response.status_code == 422
        
    def test_login_success(self, client, test_user_data):
        """Test la connexion réussie"""
        # Créer l'utilisateur d'abord
        client.post("/auth/register", json=test_user_data)
        
        # Tenter la connexion
        login_data = {
            "username": test_user_data["email"],
            "password": test_user_data["password"]
        }
        response = client.post("/auth/login", data=login_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert len(data["access_token"]) > 0
        
    def test_login_wrong_email(self, client, test_user_data):
        """Test la connexion avec un email incorrect"""
        login_data = {
            "username": "wrong@example.com",
            "password": test_user_data["password"]
        }
        response = client.post("/auth/login", data=login_data)
        
        assert response.status_code == 401
        assert "incorrect" in response.json()["detail"].lower()
        
    def test_login_wrong_password(self, client, test_user_data):
        """Test la connexion avec un mot de passe incorrect"""
        # Créer l'utilisateur d'abord
        client.post("/auth/register", json=test_user_data)
        
        login_data = {
            "username": test_user_data["email"],
            "password": "wrongpassword"
        }
        response = client.post("/auth/login", data=login_data)
        
        assert response.status_code == 401
        assert "incorrect" in response.json()["detail"].lower()
        
    def test_login_nonexistent_user(self, client):
        """Test la connexion avec un utilisateur qui n'existe pas"""
        login_data = {
            "username": "nonexistent@example.com",
            "password": "anypassword"
        }
        response = client.post("/auth/login", data=login_data)
        
        assert response.status_code == 401
        
    def test_get_current_user_success(self, client, test_user_data):
        """Test la récupération des infos utilisateur avec token valide"""
        # Créer et connecter l'utilisateur
        client.post("/auth/register", json=test_user_data)
        login_data = {
            "username": test_user_data["email"],
            "password": test_user_data["password"]
        }
        login_response = client.post("/auth/login", data=login_data)
        token = login_response.json()["access_token"]
        
        # Récupérer les infos utilisateur
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/users/me", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user_data["email"]
        assert data["name"] == test_user_data["name"]
        assert data["role"] == test_user_data["role"]
        assert "hashed_password" not in data
        
    def test_get_current_user_invalid_token(self, client):
        """Test la récupération des infos avec un token invalide"""
        headers = {"Authorization": "Bearer invalid_token"}
        response = client.get("/users/me", headers=headers)
        
        assert response.status_code == 401
        
    def test_get_current_user_no_token(self, client):
        """Test la récupération des infos sans token"""
        response = client.get("/users/me")
        
        assert response.status_code == 401
        
    def test_logout_success(self, client, test_user_data):
        """Test la déconnexion réussie"""
        # Créer et connecter l'utilisateur
        client.post("/auth/register", json=test_user_data)
        login_data = {
            "username": test_user_data["email"],
            "password": test_user_data["password"]
        }
        login_response = client.post("/auth/login", data=login_data)
        token = login_response.json()["access_token"]
        
        # Déconnexion
        headers = {"Authorization": f"Bearer {token}"}
        response = client.post("/auth/logout", headers=headers)
        
        assert response.status_code == 200
        assert "logout" in response.json()["message"].lower()
        
    def test_full_auth_flow(self, client, test_user_data):
        """Test le flux d'authentification complet"""
        # 1. Enregistrement
        register_response = client.post("/auth/register", json=test_user_data)
        assert register_response.status_code == 201
        
        # 2. Connexion
        login_data = {
            "username": test_user_data["email"],
            "password": test_user_data["password"]
        }
        login_response = client.post("/auth/login", data=login_data)
        assert login_response.status_code == 200
        token = login_response.json()["access_token"]
        
        # 3. Accès aux infos utilisateur
        headers = {"Authorization": f"Bearer {token}"}
        user_response = client.get("/users/me", headers=headers)
        assert user_response.status_code == 200
        assert user_response.json()["email"] == test_user_data["email"]
        
        # 4. Déconnexion
        logout_response = client.post("/auth/logout", headers=headers)
        assert logout_response.status_code == 200
        
    def test_token_expiration(self, client, test_user_data):
        """Test l'expiration du token (simulation avec token expiré)"""
        # Créer l'utilisateur
        client.post("/auth/register", json=test_user_data)
        
        # Créer un token manuellement expiré
        from datetime import datetime, timedelta
        from jose import jwt
        
        expired_data = {
            "sub": test_user_data["email"],
            "exp": datetime.utcnow() - timedelta(hours=1)  # Expiré
        }
        
        # Utiliser les mêmes secrets que le service
        from app.core.config import settings
        expired_token = jwt.encode(expired_data, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
        
        headers = {"Authorization": f"Bearer {expired_token}"}
        response = client.get("/users/me", headers=headers)
        
        assert response.status_code == 401
