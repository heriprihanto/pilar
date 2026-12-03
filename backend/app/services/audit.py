from sqlalchemy.orm import Session

from app.models.iam import AuditLog


def record(
    session: Session, actor_id, action, entity_type, entity_id, request_id, before=None, after=None
):
    session.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request_id=request_id,
            before_json=before,
            after_json=after,
        )
    )
