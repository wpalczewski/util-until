"""Alembic entry point: connects to the database from our settings and runs migrations."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from api.config import get_settings
from api.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Autogenerate compares this metadata (our models) with the live database.
target_metadata = Base.metadata


def run_migrations() -> None:
    # The URL comes from .env / environment variables, not from alembic.ini.
    engine = create_engine(get_settings().database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
