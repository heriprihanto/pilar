from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request
from sqlalchemy import func, select

from app.api.dependencies import Actor, Db
from app.core.errors import AppError
from app.models.iam import Region
from app.models.instruments import (
    Category,
    Instrument,
    Question,
    Subcategory,
    Unit,
)
from app.schemas.instruments import (
    ImportCommitInput,
    ImportPreviewInput,
    InstrumentCreate,
    InstrumentPatch,
    InstrumentQuestionsInput,
    InstrumentRulesInput,
    MasterCreate,
    MasterPatch,
    PreviewInput,
    QuestionCreate,
    QuestionMetadata,
    QuestionPatch,
    SubcategoryCreate,
    VersionedMutation,
)
from app.services import instruments as service
from app.services import question_import
from app.services.audit import record

router = APIRouter(tags=["instruments"])


@router.get("/metadata/cities")
def cities(session: Db, actor: Actor):
    ids = service.managed_cities(session, actor)
    return [
        {"id": r.id, "name": r.name, "code": r.code}
        for r in session.scalars(select(Region).where(Region.id.in_(ids)).order_by(Region.code))
    ]


def install_master_routes(path, model, schema):
    def listing(
        session: Db,
        actor: Actor,
        owner_city_id: UUID | None = None,
        page: int = Query(1, ge=1),
        page_size: int = Query(25, ge=1, le=100),
    ):
        query = select(model).where(model.owner_city_id.in_(service.managed_cities(session, actor)))
        if owner_city_id:
            query = query.where(model.owner_city_id == owner_city_id)
        total = session.scalar(select(func.count()).select_from(query.subquery()))
        return {
            "items": [
                service.master_data(row)
                for row in session.scalars(
                    query.order_by(model.name, model.id)
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def create(payload, request: Request, session: Db, actor: Actor):
        service.require_city(session, actor, payload.owner_city_id)
        if model is Subcategory:
            service.related(session, Category, payload.category_id, payload.owner_city_id)
        if model is Unit and len(payload.name) > 100:
            raise AppError(422, "INVALID_METADATA", "Nama satuan maksimal 100 karakter.")
        row = model(**payload.model_dump())
        session.add(row)
        session.flush()
        record(session, actor.user.id, path + ".create", path, row.id, request.state.request_id)
        session.commit()
        return service.master_data(row)

    create.__annotations__["payload"] = schema

    def patch(resource_id: UUID, payload: MasterPatch, request: Request, session: Db, actor: Actor):
        row = service.owned(session, actor, model, resource_id, lock=True)
        values = payload.model_dump(exclude_unset=True)
        if any(value is None for value in values.values()) or (
            model is Unit and len(values.get("name", "")) > 100
        ):
            raise AppError(422, "INVALID_METADATA", "Nilai metadata tidak valid.")
        before = {key: getattr(row, key) for key in values}
        for key, value in values.items():
            setattr(row, key, value)
        record(
            session,
            actor.user.id,
            path + ".update",
            path,
            row.id,
            request.state.request_id,
            before,
            values,
        )
        session.commit()
        return service.master_data(row)

    router.add_api_route("/" + path, listing, methods=["GET"], name="list_" + path)
    router.add_api_route(
        "/" + path, create, methods=["POST"], status_code=201, name="create_" + path
    )
    router.add_api_route(
        "/" + path + "/{resource_id}", patch, methods=["PATCH"], name="patch_" + path
    )


install_master_routes("categories", Category, MasterCreate)
install_master_routes("subcategories", Subcategory, SubcategoryCreate)
install_master_routes("units", Unit, MasterCreate)


@router.get("/questions")
def questions(
    session: Db,
    actor: Actor,
    owner_city_id: UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    query = select(Question).where(
        Question.owner_city_id.in_(service.managed_cities(session, actor))
    )
    if owner_city_id:
        query = query.where(Question.owner_city_id == owner_city_id)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    return {
        "items": service.question_list_data(
            session,
            list(
                session.scalars(
                    query.order_by(Question.created_at, Question.id)
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ),
        ),
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/questions", status_code=201)
def create_question(payload: QuestionCreate, request: Request, session: Db, actor: Actor):
    service.require_city(session, actor, payload.owner_city_id)
    row = Question(owner_city_id=payload.owner_city_id, code=payload.code or "Q_" + uuid4().hex)
    session.add(row)
    session.flush()
    service.new_version(session, actor, row, payload)
    record(
        session, actor.user.id, "questions.create", "questions", row.id, request.state.request_id
    )
    session.commit()
    return service.question_detail(session, actor, row.id)


@router.get("/questions/{question_id}")
def detail_question(question_id: UUID, session: Db, actor: Actor):
    return service.question_detail(session, actor, question_id)


@router.patch("/questions/{question_id}")
def patch_question(
    question_id: UUID, payload: QuestionPatch, request: Request, session: Db, actor: Actor
):
    row = service.owned(session, actor, Question, question_id, lock=True)
    row.active = payload.active
    record(
        session,
        actor.user.id,
        "questions.update",
        "questions",
        row.id,
        request.state.request_id,
        after={"active": row.active},
    )
    session.commit()
    return service.question_data(session, row)


@router.post("/questions/{question_id}/versions", status_code=201)
def create_version(
    question_id: UUID, payload: QuestionMetadata, request: Request, session: Db, actor: Actor
):
    question = service.owned(session, actor, Question, question_id, lock=True)
    version = service.new_version(session, actor, question, payload)
    record(
        session,
        actor.user.id,
        "questions.version",
        "question_versions",
        version.id,
        request.state.request_id,
    )
    session.commit()
    return service.question_detail(session, actor, question.id)


@router.post("/imports/questions/preview")
def import_preview(payload: ImportPreviewInput, session: Db, actor: Actor):
    result, _ = question_import.preview(session, actor, payload)
    return result


@router.post("/imports/questions/commit")
def import_commit(payload: ImportCommitInput, request: Request, session: Db, actor: Actor):
    return question_import.commit(session, actor, payload, request.state.request_id)


@router.get("/instruments")
def instruments(
    session: Db,
    actor: Actor,
    owner_city_id: UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    query = select(Instrument).where(
        Instrument.owner_city_id.in_(service.managed_cities(session, actor))
    )
    if owner_city_id:
        query = query.where(Instrument.owner_city_id == owner_city_id)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    return {
        "items": [
            service.instrument_data(i)
            for i in session.scalars(
                query.order_by(Instrument.created_at.desc(), Instrument.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/instruments", status_code=201)
def create_instrument(payload: InstrumentCreate, request: Request, session: Db, actor: Actor):
    service.require_city(session, actor, payload.owner_city_id)
    row = Instrument(**payload.model_dump(), version=1, created_by=actor.user.id)
    session.add(row)
    session.flush()
    record(
        session,
        actor.user.id,
        "instruments.create",
        "instruments",
        row.id,
        request.state.request_id,
    )
    session.commit()
    return service.instrument_detail(session, actor, row.id)


@router.get("/instruments/{instrument_id}")
def detail_instrument(instrument_id: UUID, session: Db, actor: Actor):
    return service.instrument_detail(session, actor, instrument_id)


@router.patch("/instruments/{instrument_id}")
def patch_instrument(
    instrument_id: UUID, payload: InstrumentPatch, request: Request, session: Db, actor: Actor
):
    row = service.draft(session, actor, instrument_id, payload.row_version)
    previous_name = row.name
    row.name = payload.name
    row.row_version += 1
    record(
        session,
        actor.user.id,
        "instruments.update",
        "instruments",
        row.id,
        request.state.request_id,
        before={"name": previous_name},
        after={"name": row.name, "row_version": row.row_version},
    )
    session.commit()
    return service.instrument_detail(session, actor, row.id)


@router.put("/instruments/{instrument_id}/questions")
def replace_questions(
    instrument_id: UUID,
    payload: InstrumentQuestionsInput,
    request: Request,
    session: Db,
    actor: Actor,
):
    return service.set_questions(session, actor, instrument_id, payload, request.state.request_id)


@router.put("/instruments/{instrument_id}/rules")
def replace_rules(
    instrument_id: UUID, payload: InstrumentRulesInput, request: Request, session: Db, actor: Actor
):
    return service.set_rules(session, actor, instrument_id, payload, request.state.request_id)


@router.post("/instruments/{instrument_id}/validate")
def validate(instrument_id: UUID, payload: PreviewInput, session: Db, actor: Actor):
    return service.validate_instrument(session, actor, instrument_id, payload)


@router.post("/instruments/{instrument_id}/publish")
def publish(
    instrument_id: UUID, payload: VersionedMutation, request: Request, session: Db, actor: Actor
):
    return service.publish(session, actor, instrument_id, payload, request.state.request_id)


@router.post("/instruments/{instrument_id}/clone", status_code=201)
def clone(
    instrument_id: UUID, payload: VersionedMutation, request: Request, session: Db, actor: Actor
):
    return service.clone(session, actor, instrument_id, payload, request.state.request_id)
