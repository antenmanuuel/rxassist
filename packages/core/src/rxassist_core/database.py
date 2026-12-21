from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from rxassist_core.config import Settings

CONNECT_TIMEOUT_SECONDS = 5


class Base(DeclarativeBase):
    # Named constraints can be changed by later migrations.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def create_engine(settings: Settings) -> AsyncEngine:
    """Create the connection pool. No connection is opened until the first query."""
    return create_async_engine(
        settings.database_url.get_secret_value(),
        # Replace connections that died while idle, such as after a database restart.
        pool_pre_ping=True,
        # Query values can hold a question about someone's health. Errors go to the log.
        hide_parameters=True,
        connect_args={"timeout": CONNECT_TIMEOUT_SECONDS},
    )
