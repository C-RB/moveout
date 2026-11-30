from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.shared.config import settings

if context.config.config_file_name:
    fileConfig(context.config.config_file_name)


def run_migrations() -> None:
    with create_engine(settings.database_url).connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
