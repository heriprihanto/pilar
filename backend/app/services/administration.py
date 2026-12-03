from uuid import UUID

from sqlalchemy import func, select, text, update

from app.core.errors import AppError, not_found
from app.models.iam import RefreshSession, Role, User, UserAssignment
from app.schemas.iam import user_data
from app.services.audit import record
from app.services.auth import now


def admin_lock(session):
    # Serialize administration so two admins cannot concurrently remove the last administrator.
    session.execute(text("SELECT pg_advisory_xact_lock(78210421)"))


def ensure_admin_remains(session):
    session.flush()
    count = session.scalar(
        select(func.count())
        .select_from(UserAssignment)
        .join(User, User.id == UserAssignment.user_id)
        .join(Role, Role.id == UserAssignment.role_id)
        .where(User.active.is_(True), UserAssignment.active.is_(True), Role.code == "SUPERADMIN")
    )
    if not count:
        raise AppError(
            409, "LAST_ADMIN", "Administrator sistem aktif terakhir tidak boleh dinonaktifkan."
        )


def get_user(session, user_id):
    user = session.get(User, user_id)
    if not user:
        not_found()
    return user


def revoke_user_sessions(session, user_id):
    session.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == user_id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=now())
    )


def patch_user(session, actor, user_id, payload, request_id):
    admin_lock(session)
    user = get_user(session, user_id)
    before = {"active": user.active, "display_name": user.display_name}
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is None:
            raise AppError(422, "VALIDATION_FAILED", "Nilai kosong tidak diizinkan.")
        setattr(user, key, value)
    if not user.active:
        revoke_user_sessions(session, user.id)
    ensure_admin_remains(session)
    record(
        session,
        actor.user.id,
        "users.update",
        "users",
        user.id,
        request_id,
        before,
        {"active": user.active, "display_name": user.display_name},
    )
    session.commit()
    return user_data(user)


def bootstrap(session, email, display_name):
    admin_lock(session)
    if session.scalar(select(UserAssignment.id).join(Role).where(Role.code == "SUPERADMIN")):
        raise AppError(
            409, "ALREADY_BOOTSTRAPPED", "Bootstrap sudah dilakukan. Gunakan administrator aktif."
        )
    role = session.scalar(select(Role).where(Role.code == "SUPERADMIN"))
    if not role:
        raise AppError(409, "MIGRATION_REQUIRED", "Jalankan migration terlebih dahulu.")
    user = session.scalar(select(User).where(User.email == email))
    if not user:
        user = User(email=email, display_name=display_name)
        session.add(user)
        session.flush()
    user.active = True
    session.add(UserAssignment(user_id=user.id, role_id=role.id, region_id=None))
    record(session, None, "users.bootstrap", "users", user.id, str(UUID(int=0)))
    session.commit()
