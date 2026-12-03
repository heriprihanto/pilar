import base64
from io import BytesIO

from fastapi import APIRouter, Request
from fastapi.responses import Response
from openpyxl import Workbook
from pydantic import Field

from app.api.dependencies import Actor, Db
from app.schemas.iam import StrictInput
from app.services import region_import
from app.services.access import permitted_region_ids

router = APIRouter(prefix="/regions/import", tags=["region import"])


class WorkbookInput(StrictInput):
    file_base64: str = Field(min_length=1, max_length=3_000_000)


class CommitInput(WorkbookInput):
    file_hash: str = Field(pattern="^[0-9a-f]{64}$")


@router.get("/template.xlsx")
def template(session: Db, actor: Actor):
    permitted_region_ids(session, actor, "regions.manage")
    return Response(
        template_content(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="template-wilayah.xlsx"'},
    )


def template_content():
    book = Workbook()
    book.active.title = "Wilayah"
    book.active.append(region_import.HEADERS)
    output = BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()


@router.get("/template")
def template_json(session: Db, actor: Actor):
    permitted_region_ids(session, actor, "regions.manage")
    return {"file_base64": base64.b64encode(template_content()).decode()}


@router.post("/preview")
def preview(payload: WorkbookInput, session: Db, actor: Actor):
    result, _ = region_import.preview(session, actor, payload.file_base64)
    return result


@router.post("/commit")
def commit(payload: CommitInput, request: Request, session: Db, actor: Actor):
    return region_import.commit(
        session, actor, payload.file_base64, payload.file_hash, request.state.request_id
    )
