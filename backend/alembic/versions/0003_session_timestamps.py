"""Track creation and modification times on mutable authentication state.

Revision ID: 0003_session_timestamps
Revises: 4b20306f9079
"""

import sqlalchemy as sa

from alembic import op

revision = "0003_session_timestamps"
down_revision = "4b20306f9079"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("refresh_sessions", "oauth_login_attempts", "login_rate_limits"):
        op.add_column(
            table,
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
    for table in ("oauth_login_attempts", "login_rate_limits"):
        op.add_column(
            table,
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )


def downgrade():
    for table in ("oauth_login_attempts", "login_rate_limits"):
        op.drop_column(table, "created_at")
    for table in ("refresh_sessions", "oauth_login_attempts", "login_rate_limits"):
        op.drop_column(table, "updated_at")
