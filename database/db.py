from typing import Optional

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import sessionmaker

from config.settings import (
    DATABASE_URL,
    DB_CONNECT_TIMEOUT,
    DB_RETRY_ATTEMPTS,
    DB_RETRY_BASE_DELAY,
    DB_RETRY_MAX_DELAY,
)
from database.models import Base, NOTIFICATION_PRODUCT_UNIQUE_INDEX
from database.retry import retry_database


_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None


def _engine_options(database_url: str) -> dict:
    options = {
        "echo": False,
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    backend = make_url(database_url).get_backend_name()
    if backend == "postgresql":
        options["connect_args"] = {
            "connect_timeout": DB_CONNECT_TIMEOUT,
            "application_name": "kufar-parser",
        }
    elif backend == "mysql":
        options["connect_args"] = {
            "connect_timeout": DB_CONNECT_TIMEOUT,
        }

    return options


def get_engine() -> Engine:
    global _engine

    if _engine is None:
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL не задан в переменных окружения.")
        _engine = create_engine(DATABASE_URL, **_engine_options(DATABASE_URL))

    return _engine


def get_sessionmaker() -> sessionmaker:
    global _SessionLocal

    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
        )

    return _SessionLocal


def dispose_engine() -> None:
    if _engine is not None:
        _engine.dispose()


def _database_retry(func):
    return retry_database(
        attempts=DB_RETRY_ATTEMPTS,
        base_delay=DB_RETRY_BASE_DELAY,
        max_delay=DB_RETRY_MAX_DELAY,
        dispose_callback=dispose_engine,
    )(func)


@_database_retry
def wait_for_database() -> None:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


def _has_unique_notification_product_index(engine: Engine) -> bool:
    database_inspector = inspect(engine)
    unique_definitions = database_inspector.get_unique_constraints("notifications")
    index_definitions = database_inspector.get_indexes("notifications")

    return any(
        definition.get("column_names") == ["product_id"]
        for definition in unique_definitions + index_definitions
        if definition.get("unique", True)
    )


@_database_retry
def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)

    # create_all() не добавляет новые индексы к уже существующим таблицам.
    if not _has_unique_notification_product_index(engine):
        NOTIFICATION_PRODUCT_UNIQUE_INDEX.create(bind=engine, checkfirst=True)


def get_session():
    return get_sessionmaker()()
