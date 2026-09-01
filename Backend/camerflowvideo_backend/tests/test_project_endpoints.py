import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.core.db import get_db, Base
from app.models.user import User
from app.models.project import Project, WorkflowStatus
from app.schemas.project import ProjectCreate, ProjectUpdate
from jose import jwt


# Base de données de test
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_projects.db"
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
def test_user():
    """Fixture pour créer un utilisateur de test"""
    user_data = {
        "email": "projecttest@example.com",
        "name": "Project Test User",
        "password": "testpassword123",
        "role": "user"
    }
    
    db = TestingSessionLocal()
    # Créer l'utilisateur manuellement pour les tests
    from app.services.auth_service import auth_service
    
    hashed_password = auth_service.get_password_hash(user_data["password"])
    user = User(
        email=user_data["email"],
        name=user_data["name"],
        hashed_password=hashed_password,
        role=user_data["role"]
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Générer un token pour cet utilisateur
    token = auth_service.issue_token({"sub": user.email})
    
    db.close()
    return {"user": user, "token": token}


@pytest.fixture
def test_project_data():
    """Fixture pour les données de test de projet"""
    return {
        "name": "Test Video Project",
        "platforms": ["YOUTUBE", "LINKEDIN", "TIKTOK"]
    }


class TestProjectEndpoints:
    """Tests d'intégration pour les endpoints de projets"""
    
    def test_create_project_success(self, client, test_user, test_project_data):
        """Test la création réussie d'un projet"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        response = client.post("/projects", json=test_project_data, headers=headers)
        
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == test_project_data["name"]
        assert data["platforms"] == test_project_data["platforms"]
        assert data["status"] == WorkflowStatus.DRAFT.value
        assert data["user_id"] == test_user["user"].id
        assert "id" in data
        assert "created_at" in data
        
    def test_create_project_unauthorized(self, client, test_project_data):
        """Test la création de projet sans authentification"""
        response = client.post("/projects", json=test_project_data)
        
        assert response.status_code == 401
        
    def test_create_project_invalid_data(self, client, test_user):
        """Test la création de projet avec des données invalides"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        invalid_data = {"name": "", "platforms": []}  # Nom vide et plateformes vides
        
        response = client.post("/projects", json=invalid_data, headers=headers)
        
        assert response.status_code == 422  # Validation error
        
    def test_get_projects_success(self, client, test_user, test_project_data):
        """Test la récupération de la liste des projets"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer quelques projets d'abord
        for i in range(3):
            project_data = {
                "name": f"Test Project {i+1}",
                "platforms": ["YOUTUBE"]
            }
            client.post("/projects", json=project_data, headers=headers)
        
        # Récupérer la liste
        response = client.get("/projects", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 3
        
        # Vérifier la structure des projets
        for project in data[:3]:
            assert "id" in project
            assert "name" in project
            assert "platforms" in project
            assert "status" in project
            assert "user_id" in project
            assert "created_at" in project
            
    def test_get_projects_with_pagination(self, client, test_user):
        """Test la pagination de la liste des projets"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer plusieurs projets
        for i in range(5):
            project_data = {
                "name": f"Pagination Test {i+1}",
                "platforms": ["YOUTUBE"]
            }
            client.post("/projects", json=project_data, headers=headers)
        
        # Test avec pagination
        response = client.get("/projects?skip=0&limit=3", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        
        # Test avec offset
        response = client.get("/projects?skip=3&limit=3", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 2  # Au moins 2 projets restants
        
    def test_get_project_by_id_success(self, client, test_user, test_project_data):
        """Test la récupération d'un projet spécifique"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer un projet
        create_response = client.post("/projects", json=test_project_data, headers=headers)
        project_id = create_response.json()["id"]
        
        # Récupérer le projet par ID
        response = client.get(f"/projects/{project_id}", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == project_id
        assert data["name"] == test_project_data["name"]
        assert data["platforms"] == test_project_data["platforms"]
        
    def test_get_project_by_id_not_found(self, client, test_user):
        """Test la récupération d'un projet qui n'existe pas"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        fake_id = "non-existent-project-id"
        
        response = client.get(f"/projects/{fake_id}", headers=headers)
        
        assert response.status_code == 404
        
    def test_get_project_unauthorized_user(self, client, test_project_data):
        """Test l'accès à un projet par un utilisateur non autorisé"""
        # Créer un deuxième utilisateur
        user2_data = {
            "email": "user2@example.com",
            "name": "User 2",
            "password": "password123",
            "role": "user"
        }
        
        # Créer le premier utilisateur et son projet
        user1_response = client.post("/auth/register", json=user2_data)
        user1_login = client.post("/auth/login", data={
            "username": user2_data["email"],
            "password": user2_data["password"]
        })
        user1_token = user1_login.json()["access_token"]
        
        headers1 = {"Authorization": f"Bearer {user1_token}"}
        create_response = client.post("/projects", json=test_project_data, headers=headers1)
        project_id = create_response.json()["id"]
        
        # Créer un deuxième utilisateur
        user3_data = {
            "email": "user3@example.com",
            "name": "User 3",
            "password": "password123",
            "role": "user"
        }
        client.post("/auth/register", json=user3_data)
        user3_login = client.post("/auth/login", data={
            "username": user3_data["email"],
            "password": user3_data["password"]
        })
        user3_token = user3_login.json()["access_token"]
        
        # Essayer d'accéder au projet avec le deuxième utilisateur
        headers3 = {"Authorization": f"Bearer {user3_token}"}
        response = client.get(f"/projects/{project_id}", headers=headers3)
        
        assert response.status_code == 404  # Pas trouvé car pas autorisé
        
    def test_update_project_success(self, client, test_user, test_project_data):
        """Test la mise à jour réussie d'un projet"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer un projet
        create_response = client.post("/projects", json=test_project_data, headers=headers)
        project_id = create_response.json()["id"]
        
        # Mettre à jour le projet
        update_data = {
            "name": "Updated Project Name",
            "status": WorkflowStatus.SCRIPT_VALIDATED.value,
            "platforms": ["YOUTUBE", "TIKTOK"]
        }
        
        response = client.put(f"/projects/{project_id}", json=update_data, headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["status"] == update_data["status"]
        assert data["platforms"] == update_data["platforms"]
        
    def test_update_project_partial(self, client, test_user, test_project_data):
        """Test la mise à jour partielle d'un projet"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer un projet
        create_response = client.post("/projects", json=test_project_data, headers=headers)
        project_id = create_response.json()["id"]
        
        # Mise à jour partielle (uniquement le nom)
        update_data = {"name": "Partially Updated Name"}
        
        response = client.put(f"/projects/{project_id}", json=update_data, headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == update_data["name"]
        # Les autres champs ne devraient pas avoir changé
        assert data["platforms"] == test_project_data["platforms"]
        
    def test_update_project_not_found(self, client, test_user):
        """Test la mise à jour d'un projet qui n'existe pas"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        fake_id = "non-existent-project-id"
        
        update_data = {"name": "Updated Name"}
        response = client.put(f"/projects/{fake_id}", json=update_data, headers=headers)
        
        assert response.status_code == 404
        
    def test_delete_project_success(self, client, test_user, test_project_data):
        """Test la suppression réussie d'un projet"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer un projet
        create_response = client.post("/projects", json=test_project_data, headers=headers)
        project_id = create_response.json()["id"]
        
        # Supprimer le projet
        response = client.delete(f"/projects/{project_id}", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "deleted successfully" in data["message"].lower()
        
        # Vérifier que le projet n'existe plus
        get_response = client.get(f"/projects/{project_id}", headers=headers)
        assert get_response.status_code == 404
        
    def test_delete_project_not_found(self, client, test_user):
        """Test la suppression d'un projet qui n'existe pas"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        fake_id = "non-existent-project-id"
        
        response = client.delete(f"/projects/{fake_id}", headers=headers)
        
        assert response.status_code == 404
        
    def test_project_workflow_status_transitions(self, client, test_user, test_project_data):
        """Test les transitions de statut du workflow"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer un projet (statut DRAFT par défaut)
        create_response = client.post("/projects", json=test_project_data, headers=headers)
        project_id = create_response.json()["id"]
        
        assert create_response.json()["status"] == WorkflowStatus.DRAFT.value
        
        # Transition vers SCRIPT_VALIDATED
        update_data = {"status": WorkflowStatus.SCRIPT_VALIDATED.value}
        response = client.put(f"/projects/{project_id}", json=update_data, headers=headers)
        assert response.json()["status"] == WorkflowStatus.SCRIPT_VALIDATED.value
        
        # Transition vers VIDEO_READY
        update_data = {"status": WorkflowStatus.VIDEO_READY.value}
        response = client.put(f"/projects/{project_id}", json=update_data, headers=headers)
        assert response.json()["status"] == WorkflowStatus.VIDEO_READY.value
        
        # Transition vers PUBLISHED
        update_data = {"status": WorkflowStatus.PUBLISHED.value}
        response = client.put(f"/projects/{project_id}", json=update_data, headers=headers)
        assert response.json()["status"] == WorkflowStatus.PUBLISHED.value
        
    def test_get_project_with_details(self, client, test_user, test_project_data):
        """Test la récupération d'un projet avec tous ses détails"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer un projet
        create_response = client.post("/projects", json=test_project_data, headers=headers)
        project_id = create_response.json()["id"]
        
        # Récupérer les détails du projet
        response = client.get(f"/projects/{project_id}/details", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        
        # Vérifier la structure des détails
        assert "id" in data
        assert "name" in data
        assert "source_documents" in data
        assert "generation_params" in data
        assert "script_versions" in data
        assert "video_versions" in data
        
        # Les listes devraient être vides initialement
        assert isinstance(data["source_documents"], list)
        assert isinstance(data["script_versions"], list)
        assert isinstance(data["video_versions"], list)


class TestProjectValidation:
    """Tests de validation pour les endpoints de projets"""
    
    def test_project_name_validation(self, client, test_user):
        """Test la validation du nom de projet"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Nom trop court
        invalid_data = {"name": "", "platforms": ["YOUTUBE"]}
        response = client.post("/projects", json=invalid_data, headers=headers)
        assert response.status_code == 422
        
        # Nom trop long (plus de 255 caractères)
        long_name = "a" * 256
        invalid_data = {"name": long_name, "platforms": ["YOUTUBE"]}
        response = client.post("/projects", json=invalid_data, headers=headers)
        assert response.status_code == 422
        
    def test_platforms_validation(self, client, test_user):
        """Test la validation des plateformes"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Plateformes vides
        invalid_data = {"name": "Test Project", "platforms": []}
        response = client.post("/projects", json=invalid_data, headers=headers)
        assert response.status_code == 422
        
        # Plateforme invalide
        invalid_data = {"name": "Test Project", "platforms": ["INVALID_PLATFORM"]}
        response = client.post("/projects", json=invalid_data, headers=headers)
        # Le endpoint devrait accepter mais la validation Pydantic pourrait rejeter
        
    def test_workflow_status_validation(self, client, test_user, test_project_data):
        """Test la validation du statut de workflow"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # Créer un projet
        create_response = client.post("/projects", json=test_project_data, headers=headers)
        project_id = create_response.json()["id"]
        
        # Statut invalide
        invalid_data = {"status": "INVALID_STATUS"}
        response = client.put(f"/projects/{project_id}", json=invalid_data, headers=headers)
        assert response.status_code == 422
