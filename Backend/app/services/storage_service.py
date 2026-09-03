import io
import os
import urllib.parse
from typing import Optional
from minio import Minio
from app.core.minio_client import minio_client, MINIO_BUCKET, get_presigned_url
from app.core.db import get_db
from app.crud.stored_file import save_file, get_file, delete_file

class StorageService:
    def __init__(self):
        self.client = minio_client
        self.bucket_name = MINIO_BUCKET

    def put_object(self, object_name: str, data: bytes, content_type: str = "application/octet-stream") -> bool:
        """Enregistre un objet dans MinIO, avec repli sur MySQL en cas d'échec"""
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
            
            self.client.put_object(
                self.bucket_name,
                object_name,
                data=io.BytesIO(data),
                length=len(data),
                content_type=content_type
            )
            return True
        except Exception as e:
            print(f"⚠️ Erreur de stockage MinIO : {e}. Basculement vers MySQL pour {object_name}...")
            try:
                db = next(get_db())
                save_file(db, object_name, data, content_type)
                return True
            except Exception as db_e:
                print(f"❌ Erreur sauvegarde MySQL: {db_e}")
                return False

    def get_object_url(self, object_name: str, expires_in_hours: int = 24) -> Optional[str]:
        """Génère une URL présignée ou une URL interne si le fichier est dans MySQL"""
        # Vérifions d'abord en base de données au cas où il a été stocké par le fallback
        try:
            db = next(get_db())
            if get_file(db, object_name):
                host = os.getenv("API_URL", "http://localhost:8000")
                safe_name = urllib.parse.quote(object_name)
                return f"{host}/files/download?object_name={safe_name}"
        except Exception as e:
            print(f"Erreur vérification MySQL: {e}")

        # Sinon on présume qu'il est sur MinIO
        try:
            return get_presigned_url(self.bucket_name, object_name, expires_in_hours * 3600)
        except Exception as e:
            print(f"Erreur lors de l'obtention de l'URL présignée MinIO : {e}")
            return None

    def get_object_bytes(self, object_name: str) -> Optional[bytes]:
        """Lit les bytes d'un objet directement depuis MySQL ou MinIO (sans passer par HTTP)."""
        # Essai MySQL en premier (fallback local)
        try:
            db = next(get_db())
            stored = get_file(db, object_name)
            if stored and stored.data:
                return bytes(stored.data)
        except Exception as e:
            print(f"get_object_bytes: erreur MySQL: {e}")

        # Sinon tente MinIO
        try:
            response = self.client.get_object(self.bucket_name, object_name)
            return response.read()
        except Exception as e:
            print(f"get_object_bytes: erreur MinIO: {e}")
            return None

    def delete_object(self, object_name: str) -> bool:
        """Supprime un objet de MinIO et de MySQL"""
        success = False
        try:
            self.client.remove_object(self.bucket_name, object_name)
            success = True
        except Exception as e:
            print(f"Erreur suppression MinIO: {e}")
            
        try:
            db = next(get_db())
            if delete_file(db, object_name):
                success = True
        except Exception as e:
            print(f"Erreur suppression MySQL: {e}")
            
        return success

storage_service = StorageService()
