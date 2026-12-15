"""Alembic migration environment, reusing existing backend config.DATABASE_URL."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from config import settings
from db.models import Base
from db.migration_support import include_name, render_item

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def migration_options():
    return {
        "target_metadata": target_metadata,
        "include_name": include_name,
        "render_item": render_item,
        "version_table_schema": config.attributes.get("version_table_schema"),
    }


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        **migration_options(),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_on_connection(connection) -> None:
    context.configure(connection=connection, **migration_options())
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # Acceptance tests provide their own connection and isolated schema. Never
    # replace it with the application URL or close a caller-owned connection.
    connection = config.attributes.get("connection")
    if connection is not None:
        run_on_connection(connection)
        return
    connectable = create_engine(settings.database_url, poolclass=pool.NullPool)
    try:
        with connectable.connect() as connection:
            run_on_connection(connection)
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
