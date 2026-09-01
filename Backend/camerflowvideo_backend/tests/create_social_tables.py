"""
Script pour créer les tables sociales dans la base de données
"""

from sqlalchemy import create_engine, text
from app.core.config import settings
from app.core.db import Base
from app.models.social_oauth import SocialOAuthConnection, SocialPost

def create_social_tables():
    """Créer les tables pour les réseaux sociaux"""
    
    # Connexion à la base de données
    engine = create_engine(settings.DATABASE_URL)
    
    print("🔧 Création des tables sociales...")
    
    try:
        # Créer les tables
        Base.metadata.create_all(bind=engine, tables=[
            SocialOAuthConnection.__table__,
            SocialPost.__table__
        ])
        
        print("✅ Tables sociales créées avec succès!")
        
        # Vérifier que les tables existent
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name IN ('social_oauth_connections', 'social_posts')
            """))
            
            tables = [row[0] for row in result]
            print(f"📋 Tables trouvées: {', '.join(tables)}")
            
    except Exception as e:
        print(f"❌ Erreur lors de la création des tables: {e}")
        raise
    
    finally:
        engine.dispose()

if __name__ == "__main__":
    create_social_tables()
