from typing import Literal

from pydantic import BaseModel


class LiveResponse(BaseModel):
    status: Literal["ok"] = "ok"


class DatabaseChecks(BaseModel):
    database: Literal["ok"] = "ok"


class ReadyResponse(BaseModel):
    status: Literal["ready"] = "ready"
    checks: DatabaseChecks = DatabaseChecks()


class ErrorResponse(BaseModel):
    code: str
    message: str
    details: list[dict[str, object]]
    request_id: str
