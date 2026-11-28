"""scope merchant profiles per owner

Revision ID: 80ce9c062514
Revises: acd3d0ca73c8
Create Date: 2026-11-28 18:36:46.701301

The shared cache let one user's statement text set a merchant's classification for every
user. Old rows have no owner and can already be poisoned, so both directions empty the
cache; the next generation run classifies the merchants again.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "80ce9c062514"
down_revision: str | Sequence[str] | None = "acd3d0ca73c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PRIMARY_KEY = "pk_merchant_profiles"


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("DELETE FROM merchant_profiles")
    op.drop_constraint(PRIMARY_KEY, "merchant_profiles", type_="primary")
    op.add_column("merchant_profiles", sa.Column("owner_id", sa.Uuid(), nullable=False))
    op.create_primary_key(PRIMARY_KEY, "merchant_profiles", ["owner_id", "merchant_key"])


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM merchant_profiles")
    op.drop_constraint(PRIMARY_KEY, "merchant_profiles", type_="primary")
    op.drop_column("merchant_profiles", "owner_id")
    op.create_primary_key(PRIMARY_KEY, "merchant_profiles", ["merchant_key"])
