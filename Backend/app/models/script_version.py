import uuid
from sqlalchemy import Column, String, ForeignKey, Boolean, Text, DateTime, Integer
from sqlalchemy.orm import relationship
from datetime import datetime
from app.models.base import Base

class ScriptVersion(Base):
    """
    Modèle stockant une itération du scénario d'une vidéo.
    Contient le texte narratif et les instructions visuelles générées.
    """
    __tablename__ = "script_versions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Numéro séquentiel de version et contenu JSON (ou brut)
    version = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    
    # État de validation par l'utilisateur (déclenche la vidéo si True)
    is_validated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Projet d'appartenance
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    
    # Accès au projet lié
    project = relationship("Project", back_populates="script_versions")

    def __repr__(self):
        return f"<ScriptVersion(id={self.id}, version={self.version}, validated={self.is_validated})>"
