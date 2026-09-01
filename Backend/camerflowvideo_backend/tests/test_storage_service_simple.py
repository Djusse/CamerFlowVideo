import pytest
from unittest.mock import Mock, patch, MagicMock
from io import BytesIO
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.services.storage_service import StorageService, storage_service
from app.models.stored_file import StoredFile


class TestStorageService:
    """Tests unitaires pour le service de stockage"""
    
    def setup_method(self):
        """Initialisation avant chaque test"""
        self.test_object_name = "test-file.txt"
        self.test_data = b"test file content"
        self.test_content_type = "text/plain"
        
    def test_init_storage_service(self):
        """Test l'initialisation du StorageService"""
        service = StorageService()
        assert service.client is not None
        assert service.bucket_name is not None
        
    @patch('app.services.storage_service.minio_client')
    @patch('app.services.storage_service.MINIO_BUCKET', 'test-bucket')
    def test_put_object_minio_success(self, mock_minio_client):
        """Test l'enregistrement réussi dans MinIO"""
        # Configuration du mock MinIO
        mock_client_instance = Mock()
        mock_minio_client.return_value = mock_client_instance
        mock_client_instance.bucket_exists.return_value = True
        mock_client_instance.put_object = Mock()
        
        # Créer le service
        service = StorageService()
        
        # Exécution
        result = service.put_object(self.test_object_name, self.test_data, self.test_content_type)
        
        # Vérifications
        assert result is True
        mock_client_instance.bucket_exists.assert_called_once_with('test-bucket')
        mock_client_instance.put_object.assert_called_once()
        
    @patch('app.services.storage_service.minio_client')
    @patch('app.services.storage_service.MINIO_BUCKET', 'test-bucket')
    def test_put_object_minio_bucket_creation(self, mock_minio_client):
        """Test la création automatique du bucket MinIO"""
        mock_client_instance = Mock()
        mock_minio_client.return_value = mock_client_instance
        mock_client_instance.bucket_exists.return_value = False
        mock_client_instance.make_bucket = Mock()
        mock_client_instance.put_object = Mock()
        
        service = StorageService()
        
        # Exécution
        result = service.put_object(self.test_object_name, self.test_data)
        
        # Vérifications
        assert result is True
        mock_client_instance.bucket_exists.assert_called_once_with('test-bucket')
        mock_client_instance.make_bucket.assert_called_once_with('test-bucket')
        mock_client_instance.put_object.assert_called_once()
        
    @patch('app.services.storage_service.minio_client')
    @patch('app.services.storage_service.get_db')
    @patch('app.services.storage_service.save_file')
    @patch('app.services.storage_service.MINIO_BUCKET', 'test-bucket')
    def test_put_object_minio_fallback_to_mysql(self, mock_save_file, mock_get_db, mock_minio_client):
        """Test le basculement vers MySQL en cas d'échec MinIO"""
        # Configuration du mock MinIO pour lever une exception
        mock_client_instance = Mock()
        mock_minio_client.return_value = mock_client_instance
        mock_client_instance.bucket_exists.side_effect = Exception("MinIO connection error")
        
        # Configuration des mocks de base de données
        mock_db = Mock(spec=Session)
        mock_get_db.return_value = iter([mock_db])
        mock_save_file.return_value = Mock(spec=StoredFile)
        
        service = StorageService()
        
        # Exécution
        result = service.put_object(self.test_object_name, self.test_data, self.test_content_type)
        
        # Vérifications
        assert result is True
        mock_get_db.assert_called_once()
        mock_save_file.assert_called_once_with(mock_db, self.test_object_name, self.test_data, self.test_content_type)
        
    @patch('app.services.storage_service.minio_client')
    @patch('app.services.storage_service.get_db')
    @patch('app.services.storage_service.save_file')
    @patch('app.services.storage_service.MINIO_BUCKET', 'test-bucket')
    def test_put_object_both_storage_fail(self, mock_save_file, mock_get_db, mock_minio_client):
        """Test l'échec complet des deux systèmes de stockage"""
        # Configuration du mock MinIO pour lever une exception
        mock_client_instance = Mock()
        mock_minio_client.return_value = mock_client_instance
        mock_client_instance.bucket_exists.side_effect = Exception("MinIO error")
        
        # Configuration du mock MySQL pour lever une exception
        mock_db = Mock(spec=Session)
        mock_get_db.return_value = iter([mock_db])
        mock_save_file.side_effect = Exception("MySQL error")
        
        service = StorageService()
        
        # Exécution
        result = service.put_object(self.test_object_name, self.test_data)
        
        # Vérifications
        assert result is False
        mock_get_db.assert_called_once()
        mock_save_file.assert_called_once()
        
    @patch('app.services.storage_service.get_db')
    @patch('app.services.storage_service.get_file')
    @patch('app.services.storage_service.get_presigned_url')
    @patch('app.services.storage_service.os.getenv')
    def test_get_object_url_mysql_fallback(self, mock_getenv, mock_get_presigned_url, mock_get_file, mock_get_db):
        """Test la génération d'URL pour fichier stocké dans MySQL"""
        # Configuration des mocks
        mock_db = Mock(spec=Session)
        mock_get_db.return_value = iter([mock_db])
        mock_file = Mock(spec=StoredFile)
        mock_get_file.return_value = mock_file
        mock_getenv.return_value = "http://test-api:8000"
        
        # Exécution
        result = storage_service.get_object_url(self.test_object_name)
        
        # Vérifications
        assert result is not None
        assert "http://test-api:8000/files/download" in result
        assert self.test_object_name in result
        mock_get_db.assert_called_once()
        mock_get_file.assert_called_once_with(mock_db, self.test_object_name)
        mock_get_presigned_url.assert_not_called()
        
    @patch('app.services.storage_service.get_db')
    @patch('app.services.storage_service.get_file')
    @patch('app.services.storage_service.get_presigned_url')
    def test_get_object_url_minio_success(self, mock_get_presigned_url, mock_get_file, mock_get_db):
        """Test la génération d'URL présignée MinIO"""
        # Configuration des mocks
        mock_db = Mock(spec=Session)
        mock_get_db.return_value = iter([mock_db])
        mock_get_file.return_value = None  # Pas dans MySQL
        mock_get_presigned_url.return_value = "https://minio-presigned-url.com/file"
        
        # Exécution
        result = storage_service.get_object_url(self.test_object_name, expires_in_hours=2)
        
        # Vérifications
        assert result == "https://minio-presigned-url.com/file"
        mock_get_db.assert_called_once()
        mock_get_file.assert_called_once_with(mock_db, self.test_object_name)
        mock_get_presigned_url.assert_called_once()
        
    @patch('app.services.storage_service.get_db')
    @patch('app.services.storage_service.get_file')
    @patch('app.services.storage_service.get_presigned_url')
    def test_get_object_url_both_fail(self, mock_get_presigned_url, mock_get_file, mock_get_db):
        """Test l'échec de génération d'URL des deux systèmes"""
        # Configuration des mocks
        mock_db = Mock(spec=Session)
        mock_get_db.return_value = iter([mock_db])
        mock_get_file.side_effect = Exception("MySQL error")
        mock_get_presigned_url.side_effect = Exception("MinIO error")
        
        # Exécution
        result = storage_service.get_object_url(self.test_object_name)
        
        # Vérifications
        assert result is None
        mock_get_db.assert_called_once()
        mock_get_file.assert_called_once()
        mock_get_presigned_url.assert_called_once()
        
    @patch('app.services.storage_service.minio_client')
    @patch('app.services.storage_service.get_db')
    @patch('app.services.storage_service.delete_file')
    @patch('app.services.storage_service.MINIO_BUCKET', 'test-bucket')
    def test_delete_object_minio_success(self, mock_delete_file, mock_get_db, mock_minio_client):
        """Test la suppression réussie depuis MinIO"""
        # Configuration du mock MinIO
        mock_client_instance = Mock()
        mock_minio_client.return_value = mock_client_instance
        mock_client_instance.remove_object = Mock()
        
        # Configuration du mock MySQL
        mock_db = Mock(spec=Session)
        mock_get_db.return_value = iter([mock_db])
        mock_delete_file.return_value = False  # Pas dans MySQL
        
        service = StorageService()
        
        # Exécution
        result = service.delete_object(self.test_object_name)
        
        # Vérifications
        assert result is True
        mock_client_instance.remove_object.assert_called_once_with('test-bucket', self.test_object_name)
        mock_get_db.assert_called_once()
        mock_delete_file.assert_called_once_with(mock_db, self.test_object_name)
        
    @patch('app.services.storage_service.minio_client')
    @patch('app.services.storage_service.get_db')
    @patch('app.services.storage_service.delete_file')
    @patch('app.services.storage_service.MINIO_BUCKET', 'test-bucket')
    def test_delete_object_mysql_success(self, mock_delete_file, mock_get_db, mock_minio_client):
        """Test la suppression réussie depuis MySQL"""
        # Configuration du mock MinIO (échec)
        mock_client_instance = Mock()
        mock_minio_client.return_value = mock_client_instance
        mock_client_instance.remove_object.side_effect = Exception("MinIO error")
        
        # Configuration du mock MySQL (succès)
        mock_db = Mock(spec=Session)
        mock_get_db.return_value = iter([mock_db])
        mock_delete_file.return_value = True
        
        service = StorageService()
        
        # Exécution
        result = service.delete_object(self.test_object_name)
        
        # Vérifications
        assert result is True
        mock_client_instance.remove_object.assert_called_once()
        mock_get_db.assert_called_once()
        mock_delete_file.assert_called_once_with(mock_db, self.test_object_name)
        
    @patch('app.services.storage_service.minio_client')
    @patch('app.services.storage_service.get_db')
    @patch('app.services.storage_service.delete_file')
    @patch('app.services.storage_service.MINIO_BUCKET', 'test-bucket')
    def test_delete_object_both_fail(self, mock_delete_file, mock_get_db, mock_minio_client):
        """Test l'échec de suppression des deux systèmes"""
        # Configuration des mocks pour échec
        mock_client_instance = Mock()
        mock_minio_client.return_value = mock_client_instance
        mock_client_instance.remove_object.side_effect = Exception("MinIO error")
        
        mock_db = Mock(spec=Session)
        mock_get_db.return_value = iter([mock_db])
        mock_delete_file.return_value = False
        
        service = StorageService()
        
        # Exécution
        result = service.delete_object(self.test_object_name)
        
        # Vérifications
        assert result is False
        mock_client_instance.remove_object.assert_called_once()
        mock_get_db.assert_called_once()
        mock_delete_file.assert_called_once()


class TestStoredFileCRUD:
    """Tests unitaires pour les opérations CRUD sur StoredFile"""
    
    def setup_method(self):
        """Initialisation avant chaque test"""
        self.mock_db = Mock(spec=Session)
        self.test_object_name = "test-file.txt"
        self.test_data = b"test content"
        self.test_content_type = "text/plain"
        
        self.mock_stored_file = Mock(spec=StoredFile)
        self.mock_stored_file.object_name = self.test_object_name
        self.mock_stored_file.content_type = self.test_content_type
        self.mock_stored_file.data = self.test_data
        
    def test_save_file_new(self):
        """Test la création d'un nouveau fichier"""
        from app.crud.stored_file import save_file
        
        # Configuration du mock
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        self.mock_db.add = Mock()
        self.mock_db.commit = Mock()
        self.mock_db.refresh = Mock()
        
        # Exécution
        result = save_file(self.mock_db, self.test_object_name, self.test_data, self.test_content_type)
        
        # Vérifications
        self.mock_db.add.assert_called_once()
        self.mock_db.commit.assert_called_once()
        self.mock_db.refresh.assert_called_once()
        
        # Vérification de l'objet créé
        created_file = self.mock_db.add.call_args[0][0]
        assert created_file.object_name == self.test_object_name
        assert created_file.content_type == self.test_content_type
        assert created_file.data == self.test_data
        
    def test_save_file_update_existing(self):
        """Test la mise à jour d'un fichier existant"""
        from app.crud.stored_file import save_file
        
        # Configuration du mock (fichier existe)
        self.mock_db.query.return_value.filter.return_value.first.return_value = self.mock_stored_file
        self.mock_db.commit = Mock()
        self.mock_db.refresh = Mock()
        
        new_data = b"updated content"
        new_content_type = "application/json"
        
        # Exécution
        result = save_file(self.mock_db, self.test_object_name, new_data, new_content_type)
        
        # Vérifications
        assert self.mock_stored_file.data == new_data
        assert self.mock_stored_file.content_type == new_content_type
        self.mock_db.commit.assert_called_once()
        self.mock_db.refresh.assert_called_once()
        self.mock_db.add.assert_not_called()  # Pas d'ajout pour une mise à jour
        
    def test_get_file_success(self):
        """Test la récupération réussie d'un fichier"""
        from app.crud.stored_file import get_file
        
        # Configuration du mock
        self.mock_db.query.return_value.filter.return_value.first.return_value = self.mock_stored_file
        
        # Exécution
        result = get_file(self.mock_db, self.test_object_name)
        
        # Vérifications
        assert result == self.mock_stored_file
        self.mock_db.query.assert_called_once_with(StoredFile)
        self.mock_db.query.return_value.filter.assert_called_once()
        self.mock_db.query.return_value.filter.return_value.first.assert_called_once()
        
    def test_get_file_not_found(self):
        """Test la récupération d'un fichier qui n'existe pas"""
        from app.crud.stored_file import get_file
        
        # Configuration du mock
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        
        # Exécution
        result = get_file(self.mock_db, self.test_object_name)
        
        # Vérifications
        assert result is None
        
    def test_delete_file_success(self):
        """Test la suppression réussie d'un fichier"""
        from app.crud.stored_file import delete_file
        
        # Configuration du mock
        self.mock_db.query.return_value.filter.return_value.first.return_value = self.mock_stored_file
        self.mock_db.delete = Mock()
        self.mock_db.commit = Mock()
        
        # Exécution
        result = delete_file(self.mock_db, self.test_object_name)
        
        # Vérifications
        assert result is True
        self.mock_db.delete.assert_called_once_with(self.mock_stored_file)
        self.mock_db.commit.assert_called_once()
        
    def test_delete_file_not_found(self):
        """Test la suppression d'un fichier qui n'existe pas"""
        from app.crud.stored_file import delete_file
        
        # Configuration du mock
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        
        # Exécution
        result = delete_file(self.mock_db, self.test_object_name)
        
        # Vérifications
        assert result is False
        self.mock_db.delete.assert_not_called()
        self.mock_db.commit.assert_not_called()


class TestStorageServiceIntegration:
    """Tests d'intégration pour le service de stockage"""
    
    def test_complete_file_lifecycle(self):
        """Test le cycle de vie complet d'un fichier"""
        with patch('app.services.storage_service.minio_client') as mock_minio_client, \
             patch('app.services.storage_service.get_db') as mock_get_db, \
             patch('app.services.storage_service.save_file') as mock_save_file, \
             patch('app.services.storage_service.get_file') as mock_get_file, \
             patch('app.services.storage_service.delete_file') as mock_delete_file, \
             patch('app.services.storage_service.get_presigned_url') as mock_get_presigned_url, \
             patch('app.services.storage_service.MINIO_BUCKET', 'test-bucket'):
            
            # Configuration des mocks
            mock_client_instance = Mock()
            mock_minio_client.return_value = mock_client_instance
            mock_client_instance.bucket_exists.return_value = True
            mock_client_instance.put_object = Mock()
            mock_client_instance.remove_object = Mock()
            
            mock_db = Mock(spec=Session)
            mock_get_db.return_value = iter([mock_db])
            
            service = StorageService()
            
            # 1. Stockage du fichier (succès MinIO)
            result = service.put_object("test.txt", b"content", "text/plain")
            assert result is True
            
            # 2. Récupération de l'URL (MinIO)
            mock_get_file.return_value = None
            mock_get_presigned_url.return_value = "https://minio-url.com/test.txt"
            url = service.get_object_url("test.txt")
            assert url == "https://minio-url.com/test.txt"
            
            # 3. Suppression du fichier
            mock_delete_file.return_value = False
            result = service.delete_object("test.txt")
            assert result is True
