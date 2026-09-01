"""
Base SQLAlchemy déclarative.
Classe de base pour tous les modèles de la base de données.
Fournit les métadonnées et le mapping ORM.
"""

from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()
