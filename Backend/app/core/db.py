import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Charge les variables d'environnement depuis le fichier .env
load_dotenv()

# Configuration de la base de données
# On respecte les variables d'environnement fournies (priorité à DB_*)
DB_HOST = os.getenv("DB_HOST", os.getenv("MYSQL_HOST", "localhost"))
DB_PORT = os.getenv("DB_PORT", os.getenv("MYSQL_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", os.getenv("MYSQL_DATABASE", "camerflowvideo"))
DB_USER = os.getenv("DB_USER", os.getenv("MYSQL_USER", "camerflowvideo_user"))
DB_PASS = os.getenv("DB_PASS", os.getenv("MYSQL_PASSWORD", "camerflowvideo_pass"))

encoded_user = quote_plus(DB_USER)
encoded_pass = quote_plus(DB_PASS)

DATABASE_URL = f"mysql+pymysql://{encoded_user}:{encoded_pass}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Fonction pour obtenir une session de base de données
def get_db():
    """
    Générateur de session de base de données (Dependency Injection).
    Crée une nouvelle session pour chaque requête et la ferme une fois terminée.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Fonction pour initialiser les tables et effectuer les migrations légères
def init_db():
    """
    Initialise la base de données.
    1. Crée toutes les tables définies dans les modèles SQLAlchemy si elles n'existent pas.
    2. Effectue des migrations manuelles (ALTER TABLE) pour ajouter les colonnes manquantes
       ou mettre à jour les types ENUM sans avoir recours à Alembic pour des changements mineurs.
    """
    from app.models.base import Base
    from sqlalchemy import text
    # Import de TOUS les modèles pour qu'ils soient enregistrés dans Base.metadata
    from app.models import user, project, source_document, generation_params, script_version, video_version, publication, stored_file, pipeline  # noqa: F401
    from app.models.social_oauth import SocialOAuthConnection, SocialPost  # noqa: F401
    from app.models.auto_publish_config import AutoPublishConfig  # noqa: F401
    from app.models.company_branding import CompanyBranding  # noqa: F401
    from app.models.video_settings import VideoSettings  # noqa: F401

    # Créer les tables si elles n'existent pas
    Base.metadata.create_all(bind=engine)

    # Migration manuelle pour les colonnes manquantes dans la table video_versions
    with engine.connect() as conn:
        # Vérifier si la colonne 'provider' existe
        result = conn.execute(text("SHOW COLUMNS FROM video_versions LIKE 'provider'"))
        if not result.fetchone():
            print("Adding 'provider' column to video_versions...")
            conn.execute(text("ALTER TABLE video_versions ADD COLUMN provider VARCHAR(50) NULL"))
            conn.commit()

        # Vérifier si la colonne 'metadata_json' existe (stockage de métadonnées additionnelles)
        result = conn.execute(text("SHOW COLUMNS FROM video_versions LIKE 'metadata_json'"))
        if not result.fetchone():
            print("Adding 'metadata_json' column to video_versions...")
            conn.execute(text("ALTER TABLE video_versions ADD COLUMN metadata_json JSON NULL"))
            conn.commit()

        # ── Migration VideoFormat enum (generation_params.format) ────────────
        # S'assure que la colonne ENUM MySQL contient TOUTES les valeurs supportées.
        # Utile lors de l'ajout de nouveaux formats de sortie vidéo.
        target_enum = (
            "'LANDSCAPE_HD','LANDSCAPE_FHD',"
            "'PORTRAIT_HD','PORTRAIT_FHD',"
            "'LANDSCAPE_16_9','VERTICAL_9_16'"
        )
        col_result = conn.execute(
            text("SHOW COLUMNS FROM generation_params LIKE 'format'")
        )
        col_row = col_result.fetchone()
        if col_row:
            current_type = col_row[1]  # ex: "enum('LANDSCAPE_HD','PORTRAIT_HD',...)"
            missing = [v.strip("'") for v in target_enum.split(",")
                       if v not in current_type]
            if missing:
                print(f"⚙️  Migration VideoFormat enum — ajout de: {missing}")
                conn.execute(text(
                    f"ALTER TABLE generation_params "
                    f"MODIFY COLUMN format ENUM({target_enum}) NOT NULL"
                ))
                conn.commit()
                print("✅ Enum generation_params.format mis à jour")

        # Migration pour ajouter project_id dans social_posts si manquant
        # Permet de lier une publication sur les réseaux sociaux directement à un projet.
        result = conn.execute(text("SHOW COLUMNS FROM social_posts LIKE 'project_id'"))
        if not result.fetchone():
            print("Adding 'project_id' column to social_posts...")
            conn.execute(text("ALTER TABLE social_posts ADD COLUMN project_id VARCHAR(36) NULL, ADD CONSTRAINT fk_social_posts_project FOREIGN KEY (project_id) REFERENCES projects(id)"))
            conn.commit()

        # Migrations Pipeline V2 : le contexte de publication est figé sur le
        # batch pour que les traitements différés gardent le mode accepté au lancement.
        pipeline_columns = (
            ("publication_mode", "VARCHAR(20) NOT NULL DEFAULT 'SIMULATION'"),
            ("real_publication_confirmed", "BOOLEAN NOT NULL DEFAULT FALSE"),
            ("source", "VARCHAR(40) NOT NULL DEFAULT 'excel_direct'"),
        )
        for column_name, column_definition in pipeline_columns:
            result = conn.execute(text(
                f"SHOW COLUMNS FROM pipeline_batches LIKE '{column_name}'"
            ))
            if not result.fetchone():
                print(f"Adding '{column_name}' column to pipeline_batches...")
                conn.execute(text(
                    f"ALTER TABLE pipeline_batches ADD COLUMN {column_name} {column_definition}"
                ))
                conn.commit()

    print("✅ Tables de la base de données vérifiées/créées")
