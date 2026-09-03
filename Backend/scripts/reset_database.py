import sys
import os
from sqlalchemy import MetaData, text

# Assurer que le chemin du projet est dans PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.core.db import engine
from app.models.base import Base
# Import de tous les modèles pour s'assurer qu'ils sont enregistrés dans Base.metadata
import app.models.user
import app.models.project
import app.models.source_document
import app.models.generation_params
import app.models.script_version
import app.models.video_version
import app.models.publication
import app.models.social_oauth
import app.models.pipeline
import app.models.prompt_template
import app.models.auto_publish_config

def reset_db():
    print("🔄 Début du vidage complet de la base de données...")
    with engine.connect() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        
        meta = MetaData()
        meta.reflect(bind=engine)
        for table in reversed(meta.sorted_tables):
            print(f"  ❌ Suppression de la table `{table.name}`...")
            conn.execute(text(f"DROP TABLE IF EXISTS `{table.name}`;"))
            
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        conn.commit()
    
    print("✨ Re-création des tables de la base de données...")
    Base.metadata.create_all(bind=engine)
    print("✅ Base de données complètement vidée et réinitialisée avec succès !")

if __name__ == "__main__":
    reset_db()
