from sqlalchemy.orm import Session

from app.repositories.health import check_database


def check_readiness(session: Session) -> None:
    check_database(session)
