from collections.abc import Iterator
from functools import lru_cache
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


@lru_cache(maxsize=8)
def _engine_for_url(url: str):
    return create_engine(url, pool_pre_ping=True)


def _resolve_url(database_url: str | None = None) -> str:
    url = database_url or os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL must be set for database operations")
    return url


def make_engine(database_url: str | None = None):
    return _engine_for_url(_resolve_url(database_url))


def make_session_factory(database_url: str | None = None) -> sessionmaker[Session]:
    return sessionmaker(bind=make_engine(database_url), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    factory = make_session_factory()
    with factory() as session:
        yield session
