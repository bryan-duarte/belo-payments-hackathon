"""add demo users

Revision ID: f3b8d1c6a2e9
Revises: e4a1c9d2b7f3
Create Date: 2026-11-29 20:45:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f3b8d1c6a2e9"
down_revision: str | Sequence[str] | None = "e4a1c9d2b7f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_demo", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("users", "is_demo")
