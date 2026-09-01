from sqlalchemy import Column, String, Integer, LargeBinary, DateTime
from datetime import datetime
from .base import Base

class StoredFile(Base):
    """
    Modèle de stockage de fichiers binaires en base de données.
    Utilisé pour stocker les logos et autres ressources visuelles de branding.
    """
    __tablename__ = "stored_files"

    # Nom unique servant d'identifiant (ex: user_logo_123.png)
    object_name = Column(String(255), primary_key=True, index=True)
    
    # Type MIME du contenu (ex: image/png, image/jpeg)
    content_type = Column(String(100))
    
    # Flux binaire brut du fichier
    data = Column(LargeBinary(length=(2**32)-1))  # supporte jusqu'à 4Go
    
    # Date d'enregistrement
    created_at = Column(DateTime, default=datetime.utcnow)
