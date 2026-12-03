from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import forbidden, not_found
from app.models.iam import Permission, Region, Role, RolePermission, User, UserAssignment


@dataclass
class Grant:
    role: str
    region_id: UUID | None
    permissions: set[str]


@dataclass
class Principal:
    user: User
    grants: list[Grant]

    def system(self, permission: str) -> bool:
        return any(g.role == "SUPERADMIN" and permission in g.permissions for g in self.grants)

    def require_system(self, permission: str):
        if not self.system(permission):
            forbidden()


def active_regions(session: Session) -> dict[UUID, Region]:
    regions = {r.id: r for r in session.scalars(select(Region))}
    valid = {}
    for region in regions.values():
        current = region
        visited = set()
        while current and current.active and current.id not in visited:
            visited.add(current.id)
            if current.parent_id is None:
                valid[region.id] = region
                break
            current = regions.get(current.parent_id)
    return valid


def load_principal(session: Session, user: User) -> Principal:
    valid = active_regions(session)
    grants = {}
    rows = session.execute(
        select(UserAssignment, Role.code, Permission.code)
        .join(Role, Role.id == UserAssignment.role_id)
        .outerjoin(RolePermission, RolePermission.role_id == Role.id)
        .outerjoin(Permission, Permission.id == RolePermission.permission_id)
        .where(UserAssignment.user_id == user.id, UserAssignment.active.is_(True))
    )
    for assignment, role, permission in rows:
        if role != "SUPERADMIN" and assignment.region_id not in valid:
            continue
        grant = grants.setdefault(assignment.id, Grant(role, assignment.region_id, set()))
        if permission:
            grant.permissions.add(permission)
    return Principal(user, list(grants.values()))


def permitted_region_ids(session: Session, principal: Principal, permission: str) -> set[UUID]:
    all_regions = {r.id: r for r in session.scalars(select(Region))}
    if principal.system(permission):
        return set(all_regions)
    if not any(permission in g.permissions for g in principal.grants):
        forbidden()
    valid = active_regions(session)
    roots = {g.region_id for g in principal.grants if permission in g.permissions}
    result = set()
    for region in valid.values():
        current = region
        while current:
            if current.id in roots:
                result.add(region.id)
                break
            current = valid.get(current.parent_id)
    return result


def region_in_scope(session, principal, region_id, permission="regions.read") -> Region:
    if region_id not in permitted_region_ids(session, principal, permission):
        not_found()
    region = session.get(Region, region_id)
    if not region:
        not_found()
    return region
