from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.schemas.health import ErrorResponse, LiveResponse, ReadyResponse
from app.services.health import check_readiness

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=LiveResponse)
def live() -> LiveResponse:
    return LiveResponse()


@router.get("/ready", response_model=ReadyResponse, responses={503: {"model": ErrorResponse}})
def ready(request: Request, session: Annotated[Session, Depends(get_session)]):
    try:
        check_readiness(session)
    except SQLAlchemyError:
        # Never include DB URL, SQL, exception text or credentials in the probe response.
        return JSONResponse(
            status_code=503,
            content={
                "code": "SERVICE_NOT_READY",
                "message": "Layanan belum siap. Silakan coba lagi.",
                "details": [],
                "request_id": request.state.request_id,
            },
        )
    return ReadyResponse()
