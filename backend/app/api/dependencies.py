from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.services.access import Principal
from app.services.auth import authenticate

Db = Annotated[Session, Depends(get_session)]


def current_principal(request: Request, session: Db):
    return authenticate(session, request)


Actor = Annotated[Principal, Depends(current_principal)]
