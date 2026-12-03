from uuid import UUID

from fastapi import APIRouter, Query, Request
from sqlalchemy import func, select

from app.api.dependencies import Actor, Db
from app.core.errors import AppError, forbidden
from app.models.iam import Region
from app.schemas.iam import RegionCreate, RegionPatch, region_data
from app.services.access import permitted_region_ids, region_in_scope
from app.services.audit import record

router = APIRouter(prefix="/regions", tags=["regions"])


@router.get("")
def regions(
    session: Db,
    actor: Actor,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    parent_id: UUID | None = None,
    level: str | None = None,
):
    allowed = permitted_region_ids(session, actor, "regions.read")
    query = select(Region).where(Region.id.in_(allowed))
    if parent_id:
        query = query.where(Region.parent_id == parent_id)
    if level:
        query = query.where(Region.level == level)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    rows = session.scalars(
        query.order_by(Region.code, Region.id).offset((page - 1) * page_size).limit(page_size)
    )
    return {
        "items": [region_data(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/tree")
def tree(session: Db, actor: Actor):
    allowed = permitted_region_ids(session, actor, "regions.read")
    nodes = {
        r.id: {**region_data(r), "children": []}
        for r in session.scalars(
            select(Region).where(Region.id.in_(allowed)).order_by(Region.code, Region.id)
        )
    }
    roots = []
    for node in nodes.values():
        if node["parent_id"] in nodes:
            nodes[node["parent_id"]]["children"].append(node)
        else:
            roots.append(node)
    return roots


@router.post("", status_code=201)
def create_region(payload: RegionCreate, request: Request, session: Db, actor: Actor):
    if payload.parent_id:
        region_in_scope(session, actor, payload.parent_id, "regions.manage")
    elif not actor.system("regions.manage"):
        forbidden()
    region = Region(**payload.model_dump())
    session.add(region)
    session.flush()
    record(session, actor.user.id, "regions.create", "regions", region.id, request.state.request_id)
    session.commit()
    return region_data(region)


@router.get("/{region_id}")
def detail(region_id: UUID, session: Db, actor: Actor):
    return region_data(region_in_scope(session, actor, region_id))


@router.patch("/{region_id}")
def patch_region(
    region_id: UUID, payload: RegionPatch, request: Request, session: Db, actor: Actor
):
    region = region_in_scope(session, actor, region_id, "regions.manage")
    values = payload.model_dump(exclude_unset=True)
    if "parent_id" in values:
        if values["parent_id"]:
            region_in_scope(session, actor, values["parent_id"], "regions.manage")
        elif not actor.system("regions.manage"):
            forbidden()
    before = {k: str(getattr(region, k)) for k in values}
    for key, value in values.items():
        if value is None and key != "parent_id":
            raise AppError(422, "VALIDATION_FAILED", "Nilai kosong tidak diizinkan.")
        setattr(region, key, value)
    record(
        session,
        actor.user.id,
        "regions.update",
        "regions",
        region.id,
        request.state.request_id,
        before,
        {k: str(v) for k, v in values.items()},
    )
    session.commit()
    return region_data(region)
