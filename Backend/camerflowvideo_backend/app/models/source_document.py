import uuid
from sqlalchemy import Column, String, ForeignKey, Enum as SqEnum
from sqlalchemy.orm import relationship
from app.models.base import Base
from app.models.enums import SourceType

class SourceDocument(Base):
    """
    Modèle représentant un document source (base documentaire).
    C'est à partir de ces documents que l'IA extrait les informations pour le script.
    """
    __tablename__ = "source_documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Type (ex: PDF, WEBSITE, TEXT_DIRECT) et nom original
    type = Column(SqEnum(SourceType), nullable=False)
    filename = Column(String(255), nullable=False) # Nom d'affichage ou titre
    
    # Lien vers le stockage (ex: MinIO) ou contenu brut encodé
    url = Column(String(2000), nullable=False)
    
    # Rattachement au projet
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    
    # Relation avec le Projet parent
    project = relationship("Project", back_populates="source_documents")

    def __repr__(self):
        return f"<SourceDocument(id={self.id}, type={self.type}, filename={self.filename})>"
