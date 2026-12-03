from uuid import UUID

from fastapi import APIRouter, Query, Request
from sqlalchemy import func, select

from app.api.dependencies import Actor, Db
from app.core.errors import AppError, not_found
from app.models.iam import Permission, Role, RolePermission, User, UserAssignment
from app.schemas.iam import AssignmentCreate, AssignmentPatch, UserCreate, UserPatch, user_data
from app.services import administration as admin
from app.services.audit import record
from app.services.catalog import ROLE_LEVELS

router = APIRouter(tags=["users"])


@router.get("/users")
def users(
    session: Db, actor: Actor, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)
):
    actor.require_system("users.manage")
    rows = session.scalars(
        select(User)
        .order_by(User.created_at, User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "items": [user_data(u) for u in rows],
        "total": session.scalar(select(func.count()).select_from(User)),
        "page": page,
        "page_size": page_size,
    }


@router.post("/users", status_code=201)
def create_user(payload: UserCreate, request: Request, session: Db, actor: Actor):
    actor.require_system("users.manage")
    user = User(**payload.model_dump())
    session.add(user)
    session.flush()
    record(session, actor.user.id, "users.create", "users", user.id, request.state.request_id)
    session.commit()
    return user_data(user)


@router.get("/users/{user_id}")
def user_detail(user_id: UUID, session: Db, actor: Actor):
    actor.require_system("users.manage")
    return user_data(admin.get_user(session, user_id))


@router.patch("/users/{user_id}")
def patch_user(user_id: UUID, payload: UserPatch, request: Request, session: Db, actor: Actor):
    actor.require_system("users.manage")
    return admin.patch_user(session, actor, user_id, payload, request.state.request_id)


@router.post("/users/{user_id}/revoke-sessions", status_code=204)
def revoke_sessions(user_id: UUID, request: Request, session: Db, actor: Actor):
    actor.require_system("users.manage")
    admin.get_user(session, user_id)
    admin.revoke_user_sessions(session, user_id)
    record(session, actor.user.id, "auth.revoke", "users", user_id, request.state.request_id)
    session.commit()


@router.get("/roles")
def roles(session: Db, actor: Actor):
    actor.require_system("users.manage")
    rows = session.execute(
        select(Role.code, Permission.code)
        .outerjoin(RolePermission, RolePermission.role_id == Role.id)
        .outerjoin(Permission, Permission.id == RolePermission.permission_id)
    )
    permissions = {}
    for role, permission in rows:
        permissions.setdefault(role, [])
        if permission:
            permissions[role].append(permission)
    return [
        {
            "code": r.code,
            "name": r.name,
            "scope_level": ROLE_LEVELS[r.code],
            "permissions": sorted(permissions.get(r.code, [])),
        }
        for r in session.scalars(select(Role).order_by(Role.code))
    ]


@router.get("/users/{user_id}/assignments")
def assignments(user_id: UUID, session: Db, actor: Actor):
    actor.require_system("users.manage")
    admin.get_user(session, user_id)
    return [
        {"id": a.id, "role_code": role, "region_id": a.region_id, "active": a.active}
        for a, role in session.execute(
            select(UserAssignment, Role.code)
            .join(Role, Role.id == UserAssignment.role_id)
            .where(UserAssignment.user_id == user_id)
        )
    ]


@router.post("/users/{user_id}/assignments", status_code=201)
def add_assignment(
    user_id: UUID, payload: AssignmentCreate, request: Request, session: Db, actor: Actor
):
    actor.require_system("users.manage")
    admin.admin_lock(session)
    user = admin.get_user(session, user_id)
    if not user.active:
        raise AppError(409, "INACTIVE_USER", "Aktifkan akun sebelum menambahkan penugasan.")
    role = session.scalar(select(Role).where(Role.code == payload.role_code))
    if not role:
        raise AppError(422, "INVALID_ROLE", "Role tidak ditemukan.")
    assignment = UserAssignment(user_id=user_id, role_id=role.id, region_id=payload.region_id)
    session.add(assignment)
    session.flush()  # DB trigger enforces exact role/territory level and active region.
    record(
        session,
        actor.user.id,
        "assignments.create",
        "user_assignments",
        assignment.id,
        request.state.request_id,
        after={
            "role_code": role.code,
            "region_id": str(payload.region_id) if payload.region_id else None,
        },
    )
    session.commit()
    return {
        "id": assignment.id,
        "role_code": role.code,
        "region_id": assignment.region_id,
        "active": True,
    }


@router.patch("/users/{user_id}/assignments/{assignment_id}")
def patch_assignment(
    user_id: UUID,
    assignment_id: UUID,
    payload: AssignmentPatch,
    request: Request,
    session: Db,
    actor: Actor,
):
    actor.require_system("users.manage")
    admin.admin_lock(session)
    assignment = session.get(UserAssignment, assignment_id)
    if not assignment or assignment.user_id != user_id:
        not_found()
    assignment.active = payload.active
    admin.ensure_admin_remains(session)
    record(
        session,
        actor.user.id,
        "assignments.update",
        "user_assignments",
        assignment_id,
        request.state.request_id,
        after={"active": payload.active},
    )
    session.commit()
    return {"id": assignment.id, "active": assignment.active}
