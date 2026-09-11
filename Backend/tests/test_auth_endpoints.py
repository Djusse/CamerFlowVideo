import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app as fastapi_app
from app.core.db import get_db
from app.models.base import Base
# Import all models so SQLite creates the tables via Base.metadata.create_all
import app.models.user
import app.models.refresh_token
import app.models.project
import app.models.source_document
import app.models.generation_params
import app.models.script_version
import app.models.video_version
import app.models.publication
import app.models.company_branding
from app.models.company_branding import CompanyBranding
from app.models.video_settings import VideoSettings
import app.models.pipeline
import app.models.prompt_template
import app.models.social_oauth
import app.models.stored_file
import app.models.auto_publish_config
from sqlalchemy.pool import StaticPool
from app.models.user import User
from app.schemas.user import UserCreate


SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


fastapi_app.dependency_overrides[get_db] = override_get_db


@pytest.fixture()
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(fastapi_app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def test_user_data():
    return {
        "email": "test_auth_user@example.com",
        "name": "Test User",
        "password": "TestPassword123!"
    }


class TestAuthEndpoints:
    def test_register_user_success(self, client, test_user_data):
        response = client.post("/auth/register", json=test_user_data)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    def test_register_seeds_default_branding_and_video_settings(
        self, client, test_user_data
    ):
        """L'inscription initialise les paramètres par défaut du compte.

        Après un vidage complet de la base, chaque nouvel utilisateur doit
        disposer automatiquement d'un branding et de préférences vidéo.
        """
        response = client.post("/auth/register", json=test_user_data)
        assert response.status_code == 200

        db = TestingSessionLocal()
        try:
            user = db.query(User).filter(User.email == test_user_data["email"]).first()
            assert user is not None

            branding = (
                db.query(CompanyBranding)
                .filter(CompanyBranding.user_id == user.id)
                .first()
            )
            assert branding is not None
            assert branding.company_name
            assert branding.primary_color

            settings = (
                db.query(VideoSettings)
                .filter(VideoSettings.user_id == user.id)
                .first()
            )
            assert settings is not None
            assert settings.quality == "test"
        finally:
            db.close()

    def test_register_duplicate_email(self, client, test_user_data):
        client.post("/auth/register", json=test_user_data)
        response = client.post("/auth/register", json=test_user_data)
        assert response.status_code == 400
        assert "existe déjà" in response.json()["detail"].lower()

    def test_register_invalid_email(self, client, test_user_data):
        test_user_data["email"] = "invalid-email"
        response = client.post("/auth/register", json=test_user_data)
        assert response.status_code == 422

    def test_login_success(self, client, test_user_data):
        client.post("/auth/register", json=test_user_data)
        login_data = {
            "username": test_user_data["email"],
            "password": test_user_data["password"]
        }
        response = client.post("/auth/login", data=login_data)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    def test_login_wrong_password(self, client, test_user_data):
        client.post("/auth/register", json=test_user_data)
        login_data = {
            "username": test_user_data["email"],
            "password": "WrongPassword1!"
        }
        response = client.post("/auth/login", data=login_data)
        assert response.status_code == 400

    def test_get_current_user_success(self, client, test_user_data):
        reg_res = client.post("/auth/register", json=test_user_data)
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/users/me", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user_data["email"]
        assert data["name"] == test_user_data["name"]
