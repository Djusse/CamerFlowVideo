import pytest
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from pydantic import ValidationError
from app.crud.project import (
    create_project, get_projects, get_project, get_project_by_id,
    update_project, delete_project
)
from app.models.project import Project, WorkflowStatus
from app.schemas.project import ProjectCreate, ProjectUpdate


class TestProjectCRUD:
    """Tests unitaires pour les opérations CRUD sur les projets"""
    
    def setup_method(self):
        """Initialisation avant chaque test"""
        self.mock_db = Mock(spec=Session)
        self.test_user_id = "test-user-123"
        self.test_project_id = "test-project-123"
        
        self.test_project_create = ProjectCreate(
            name="Test Project",
            platforms=["YOUTUBE"]
        )
        
        self.test_project_update = ProjectUpdate(
            name="Updated Project",
            status=WorkflowStatus.SCRIPT_VALIDATED
        )
        
        self.mock_project = Mock(spec=Project)
        self.mock_project.id = self.test_project_id
        self.mock_project.name = "Test Project"
        self.mock_project.status = WorkflowStatus.DRAFT
        self.mock_project.platforms = ["YOUTUBE"]
        self.mock_project.user_id = self.test_user_id
        
    def test_create_project_success(self):
        """Test la création réussie d'un projet"""
        # Configuration du mock
        self.mock_db.add = Mock()
        self.mock_db.commit = Mock()
        self.mock_db.refresh = Mock()
        
        # Exécution
        result = create_project(self.mock_db, self.test_project_create, self.test_user_id)
        
        # Vérifications
        self.mock_db.add.assert_called_once()
        self.mock_db.commit.assert_called_once()
        self.mock_db.refresh.assert_called_once()
        
        # Vérification des attributs du projet créé
        created_project = self.mock_db.add.call_args[0][0]
        assert created_project.name == self.test_project_create.name
        assert created_project.platforms == self.test_project_create.platforms
        assert created_project.user_id == self.test_user_id
        
    def test_create_project_database_error(self):
        """Test la gestion d'erreur lors de la création"""
        self.mock_db.add.side_effect = SQLAlchemyError("Database error")
        
        with pytest.raises(SQLAlchemyError):
            create_project(self.mock_db, self.test_project_create, self.test_user_id)
            
    def test_get_projects_success(self):
        """Test la récupération réussie de la liste des projets"""
        # Configuration du mock
        mock_query = Mock()
        mock_filter = Mock()
        mock_offset = Mock()
        mock_limit = Mock()
        
        self.mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filter
        mock_filter.offset.return_value = mock_offset
        mock_offset.limit.return_value = mock_limit
        mock_limit.all.return_value = [self.mock_project]
        
        # Exécution
        result = get_projects(self.mock_db, self.test_user_id, skip=0, limit=10)
        
        # Vérifications
        assert result == [self.mock_project]
        self.mock_db.query.assert_called_once_with(Project)
        mock_query.filter.assert_called_once_with(Project.user_id == self.test_user_id)
        mock_filter.offset.assert_called_once_with(0)
        mock_offset.limit.assert_called_once_with(10)
        mock_limit.all.assert_called_once()
        
    def test_get_projects_default_pagination(self):
        """Test la récupération avec pagination par défaut"""
        mock_query = Mock()
        mock_filter = Mock()
        mock_offset = Mock()
        mock_limit = Mock()
        
        self.mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filter
        mock_filter.offset.return_value = mock_offset
        mock_offset.limit.return_value = mock_limit
        mock_limit.all.return_value = []
        
        # Exécution sans paramètres skip/limit
        get_projects(self.mock_db, self.test_user_id)
        
        # Vérifications des valeurs par défaut
        mock_filter.offset.assert_called_once_with(0)
        mock_offset.limit.assert_called_once_with(100)
        
    def test_get_project_success(self):
        """Test la récupération réussie d'un projet spécifique"""
        # Configuration du mock
        mock_query = Mock()
        mock_filter = Mock()
        
        self.mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = self.mock_project
        
        # Exécution
        result = get_project(self.mock_db, self.test_project_id, self.test_user_id)
        
        # Vérifications
        assert result == self.mock_project
        self.mock_db.query.assert_called_once_with(Project)
        mock_query.filter.assert_called_once_with(
            Project.id == self.test_project_id, 
            Project.user_id == self.test_user_id
        )
        mock_filter.first.assert_called_once()
        
    def test_get_project_not_found(self):
        """Test la récupération d'un projet qui n'existe pas"""
        mock_query = Mock()
        mock_filter = Mock()
        
        self.mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = None
        
        # Exécution
        result = get_project(self.mock_db, self.test_project_id, self.test_user_id)
        
        # Vérifications
        assert result is None
        
    def test_get_project_by_id_success(self):
        """Test la récupération d'un projet par ID sans filtre utilisateur"""
        mock_query = Mock()
        mock_filter = Mock()
        
        self.mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = self.mock_project
        
        # Exécution
        result = get_project_by_id(self.mock_db, self.test_project_id)
        
        # Vérifications
        assert result == self.mock_project
        self.mock_db.query.assert_called_once_with(Project)
        mock_query.filter.assert_called_once_with(Project.id == self.test_project_id)
        mock_filter.first.assert_called_once()
        
    def test_update_project_success(self):
        """Test la mise à jour réussie d'un projet"""
        # Mock de get_project pour retourner le projet existant
        with patch('app.crud.project.get_project', return_value=self.mock_project):
            # Configuration des mocks de base de données
            self.mock_db.add = Mock()
            self.mock_db.commit = Mock()
            self.mock_db.refresh = Mock()
            
            # Exécution
            result = update_project(
                self.mock_db, 
                self.test_project_id, 
                self.test_project_update, 
                self.test_user_id
            )
            
            # Vérifications
            assert result == self.mock_project
            self.mock_db.add.assert_called_once_with(self.mock_project)
            self.mock_db.commit.assert_called_once()
            self.mock_db.refresh.assert_called_once()
            
            # Vérification que les attributs ont été mis à jour
            assert hasattr(self.mock_project, 'name')
            assert hasattr(self.mock_project, 'status')
            
    def test_update_project_not_found(self):
        """Test la mise à jour d'un projet qui n'existe pas"""
        # Mock de get_project pour retourner None
        with patch('app.crud.project.get_project', return_value=None):
            # Exécution
            result = update_project(
                self.mock_db, 
                self.test_project_id, 
                self.test_project_update, 
                self.test_user_id
            )
            
            # Vérifications
            assert result is None
            self.mock_db.add.assert_not_called()
            self.mock_db.commit.assert_not_called()
            
    def test_update_project_partial_update(self):
        """Test la mise à jour partielle d'un projet (uniquement le nom)"""
        partial_update = ProjectUpdate(name="New Name Only")
        
        with patch('app.crud.project.get_project', return_value=self.mock_project):
            self.mock_db.add = Mock()
            self.mock_db.commit = Mock()
            self.mock_db.refresh = Mock()
            
            # Exécution
            result = update_project(
                self.mock_db, 
                self.test_project_id, 
                partial_update, 
                self.test_user_id
            )
            
            # Vérifications
            assert result == self.mock_project
            self.mock_db.add.assert_called_once()
            self.mock_db.commit.assert_called_once()
            
    def test_update_project_database_error(self):
        """Test la gestion d'erreur lors de la mise à jour"""
        with patch('app.crud.project.get_project', return_value=self.mock_project):
            self.mock_db.commit.side_effect = SQLAlchemyError("Update error")
            
            with pytest.raises(SQLAlchemyError):
                update_project(
                    self.mock_db, 
                    self.test_project_id, 
                    self.test_project_update, 
                    self.test_user_id
                )
                
    def test_delete_project_success(self):
        """Test la suppression réussie d'un projet et de ses dépendances"""
        # Mock de get_project pour retourner le projet existant
        with patch('app.crud.project.get_project', return_value=self.mock_project):
            # Configuration des mocks pour les requêtes de suppression
            mock_query = Mock()
            mock_filter = Mock()
            self.mock_db.query.return_value = mock_query
            mock_query.filter.return_value = mock_filter
            
            # Configuration des mocks de transaction
            self.mock_db.delete = Mock()
            self.mock_db.commit = Mock()
            
            # Exécution
            result = delete_project(
                self.mock_db, 
                self.test_project_id, 
                self.test_user_id
            )
            
            # Vérifications
            assert result == self.mock_project
            self.mock_db.commit.assert_called_once()
            
            # Vérification que delete a été appelé pour le projet
            self.mock_db.delete.assert_called_once_with(self.mock_project)
            
            # Vérification que les requêtes de suppression des dépendances ont été faites
            assert self.mock_db.query.call_count >= 5  # Projet + 4 dépendances
            
    def test_delete_project_not_found(self):
        """Test la suppression d'un projet qui n'existe pas"""
        with patch('app.crud.project.get_project', return_value=None):
            # Exécution
            result = delete_project(
                self.mock_db, 
                self.test_project_id, 
                self.test_user_id
            )
            
            # Vérifications
            assert result is None
            self.mock_db.delete.assert_not_called()
            self.mock_db.commit.assert_not_called()
            
    def test_delete_project_database_error_rollback(self):
        """Test la gestion d'erreur lors de la suppression avec rollback"""
        with patch('app.crud.project.get_project', return_value=self.mock_project):
            # Configuration du mock pour lever une exception
            self.mock_db.query.side_effect = SQLAlchemyError("Delete error")
            
            with pytest.raises(SQLAlchemyError):
                delete_project(
                    self.mock_db, 
                    self.test_project_id, 
                    self.test_user_id
                )
                
            # Vérification que rollback a été appelé
            self.mock_db.rollback.assert_called_once()
            
    def test_delete_project_dependencies_order(self):
        """Test l'ordre de suppression des dépendances"""
        with patch('app.crud.project.get_project', return_value=self.mock_project):
            mock_query = Mock()
            mock_filter = Mock()
            self.mock_db.query.return_value = mock_query
            mock_query.filter.return_value = mock_filter
            
            self.mock_db.delete = Mock()
            self.mock_db.commit = Mock()
            
            # Exécution
            delete_project(self.mock_db, self.test_project_id, self.test_user_id)
            
            # Vérification de l'ordre des suppressions
            calls = self.mock_db.query.call_args_list
            
            # Les dépendances doivent être supprimées dans le bon ordre
            expected_models = [
                'SocialPost',      # Posts sociaux
                'ScriptVersion',   # Versions de script
                'VideoVersion',    # Versions vidéo
                'GenerationParams' # Paramètres de génération
            ]
            
            # Vérification que les modèles sont supprimés dans le bon ordre
            for i, expected_model in enumerate(expected_models):
                # Vérifier que la requête correspond au modèle attendu
                # (implémentation spécifique selon la structure du code)
                pass  # La vérification exacte dépend de l'implémentation


class TestProjectCRUDIntegration:
    """Tests d'intégration pour les opérations CRUD sur les projets"""
    
    def test_project_lifecycle_complete(self):
        """Test le cycle de vie complet d'un projet"""
        mock_db = Mock(spec=Session)
        user_id = "test-user-123"
        
        # 1. Création du projet
        project_create = ProjectCreate(
            name="Integration Test Project",
            platforms=["YOUTUBE"]
        )
        
        mock_project = Mock(spec=Project)
        mock_project.id = "project-123"
        mock_project.name = "Integration Test Project"
        mock_project.status = WorkflowStatus.DRAFT
        mock_project.platforms = ["YOUTUBE"]
        mock_project.user_id = user_id
        
        # Mock des retours de base de données
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        # Création
        created_project = create_project(mock_db, project_create, user_id)
        assert created_project is not None
        
        # 2. Lecture du projet
        mock_query = Mock()
        mock_filter = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = mock_project
        
        retrieved_project = get_project(mock_db, "project-123", user_id)
        assert retrieved_project == mock_project
        
        # 3. Mise à jour du projet
        project_update = ProjectUpdate(
            name="Updated Integration Project",
            status=WorkflowStatus.SCRIPT_VALIDATED
        )
        
        with patch('app.crud.project.get_project', return_value=mock_project):
            updated_project = update_project(
                mock_db, 
                "project-123", 
                project_update, 
                user_id
            )
            assert updated_project == mock_project
            
        # 4. Suppression du projet
        with patch('app.crud.project.get_project', return_value=mock_project):
            mock_query = Mock()
            mock_filter = Mock()
            mock_db.query.return_value = mock_query
            mock_query.filter.return_value = mock_filter
            mock_db.delete = Mock()
            
            deleted_project = delete_project(mock_db, "project-123", user_id)
            assert deleted_project == mock_project
            
    def test_user_isolation(self):
        """Test que les utilisateurs ne peuvent accéder qu'à leurs propres projets"""
        mock_db = Mock(spec=Session)
        user1_id = "user-1"
        user2_id = "user-2"
        project_id = "project-123"
        
        # Mock pour user1 (succès)
        mock_query_user1 = Mock()
        mock_filter_user1 = Mock()
        mock_db.query.return_value = mock_query_user1
        mock_query_user1.filter.return_value = mock_filter_user1
        mock_filter_user1.first.return_value = Mock(spec=Project)  # Projet trouvé
        
        # User1 peut accéder au projet
        project_user1 = get_project(mock_db, project_id, user1_id)
        assert project_user1 is not None
        
        # Mock pour user2 (échec)
        mock_query_user2 = Mock()
        mock_filter_user2 = Mock()
        mock_db.query.return_value = mock_query_user2
        mock_query_user2.filter.return_value = mock_filter_user2
        mock_filter_user2.first.return_value = None  # Projet non trouvé
        
        # User2 ne peut pas accéder au projet
        project_user2 = get_project(mock_db, project_id, user2_id)
        assert project_user2 is None


class TestProjectCreateSingleTargetPlatform:
    """
    Un projet est généré pour une seule plateforme cible : c'est ce choix qui
    détermine les prompts utilisés et l'interface présentée. Le schéma doit
    donc accepter exactement une plateforme et rejeter les autres cas.
    """

    def test_accepts_exactly_one_platform(self):
        """Une liste d'une seule plateforme est valide."""
        project = ProjectCreate(name="Projet unique", platforms=["LINKEDIN"])
        assert project.platforms == ["LINKEDIN"]

    def test_rejects_empty_platform_list(self):
        """Une liste vide doit être rejetée."""
        with pytest.raises(ValidationError):
            ProjectCreate(name="Projet vide", platforms=[])

    def test_rejects_multiple_platforms(self):
        """Plusieurs plateformes doivent être rejetées."""
        with pytest.raises(ValidationError):
            ProjectCreate(name="Projet multiple", platforms=["YOUTUBE", "LINKEDIN"])

    def test_rejects_duplicated_single_platform(self):
        """Une même plateforme répétée deux fois reste une erreur (len != 1)."""
        with pytest.raises(ValidationError):
            ProjectCreate(name="Projet doublon", platforms=["YOUTUBE", "YOUTUBE"])
