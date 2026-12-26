from logging.config import fileConfig

from sqlalchemy import create_engine, pool

from alembic import context

from app.core.config import get_settings
from app.core.database import Base

# Import every module's models so that their tables are registered in Base.metadata.
import app.auth.models
import app.clients.models  # noqa: F401
import app.colis.models  # noqa: F401
import app.destinataires.models  # noqa: F401
import app.livreurs.models  # noqa: F401
import app.zones.models  # noqa: F401

# Alembic Config object (gives access to the values of alembic.ini).
config = context.config

# Configure Python logging from alembic.ini.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# The tables Alembic must follow: all the models that inherit from Base.
target_metadata = Base.metadata

# The database URL comes from .env (through our Settings), never from alembic.ini.
settings = get_settings()


def run_migrations_offline() -> None:
    """Offline mode: only print the SQL, without connecting to the database."""
    context.configure(
        url=settings.database_url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Online mode: connect to PostgreSQL and apply the migrations."""
    connectable = create_engine(settings.database_url, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
