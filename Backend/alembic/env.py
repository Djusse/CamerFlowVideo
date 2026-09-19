import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# Ajouter le répertoire Backend au sys.path pour permettre l'import des modèles
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import de la Base et de TOUS les modèles pour que autogenerate les détecte
from app.models.base import Base  # noqa: E402

# Modèles v1 existants
from app.models import (  # noqa: F401, E402
    User,
    VideoVersion,
    Project,
    SourceDocument,
    GenerationParams,
    ScriptVersion,
    Publication,
    CompanyBranding,
    StoredFile,
    AutoPublishConfig,
    VideoSettings,
)
from app.models.social_oauth import SocialOAuthConnection, SocialPost  # noqa: F401, E402
from app.models.zernio import ZernioTikTokConnection  # noqa: F401, E402

# Modèles Pipeline V2 (nouveaux)
from app.models.prompt_template import PromptTemplate  # noqa: F401, E402
from app.models.pipeline import PipelineBatch, PipelineRow  # noqa: F401, E402

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
