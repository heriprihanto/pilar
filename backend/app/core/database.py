from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings


class Database:
    def __init__(self, settings: Settings) -> None:
        self.engine: Engine = create_engine(
            settings.database_url.get_secret_value(),
            pool_pre_ping=True,
            pool_timeout=settings.db_connect_timeout_seconds,
            hide_parameters=True,
            connect_args={
                "connect_timeout": settings.db_connect_timeout_seconds,
                "options": (
                    f"-c timezone=UTC -c statement_timeout={settings.db_statement_timeout_ms}"
                ),
            },
        )
        self.sessions = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)

    def dispose(self) -> None:
        self.engine.dispose()


def get_session(request: Request) -> Iterator[Session]:
    # Services own explicit commit/transaction boundaries. close() rolls back uncommitted work.
    with request.app.state.database.sessions() as session:
        yield session
