from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.dependencies import Actor, Db
from app.models.iam import AuditLog

router = APIRouter(tags=["audit"])


@router.get("/audit-logs")
def audit(
    session: Db, actor: Actor, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)
):
    actor.require_system("audit.read")
    rows = session.scalars(
        select(AuditLog)
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    keys = ("id", "actor_id", "action", "entity_type", "entity_id", "request_id", "created_at")
    return {
        "items": [{k: getattr(row, k) for k in keys} for row in rows],
        "total": session.scalar(select(func.count()).select_from(AuditLog)),
        "page": page,
        "page_size": page_size,
    }
