"""unify statement transactions into a per-user ledger with a source

Revision ID: a7c3e91f5d20
Revises: 5e1c2a9d7b40
Create Date: 2026-11-29 16:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7c3e91f5d20"
down_revision: str | Sequence[str] | None = "5e1c2a9d7b40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = "statement_transactions"
NEW = "user_transactions"


def upgrade() -> None:
    """Rename the table and keep every row id, so memory evidence still resolves."""
    op.rename_table(OLD, NEW)
    op.execute(f"ALTER TABLE {NEW} RENAME CONSTRAINT pk_{OLD} TO pk_{NEW}")
    op.execute(
        f"ALTER TABLE {NEW} RENAME CONSTRAINT fk_{OLD}_statement_id_statements "
        f"TO fk_{NEW}_statement_id_statements"
    )
    op.execute(
        f"ALTER TABLE {NEW} RENAME CONSTRAINT uq_{OLD}_owner_fingerprint "
        f"TO uq_{NEW}_owner_fingerprint"
    )
    op.execute(f"ALTER INDEX ix_{OLD}_owner_posted RENAME TO ix_{NEW}_owner_posted")
    op.execute(f"ALTER INDEX ix_{OLD}_statement_id RENAME TO ix_{NEW}_statement_id")
    op.add_column(NEW, sa.Column("source", sa.String(), server_default="statement", nullable=False))
    op.add_column(NEW, sa.Column("source_ref", sa.String(), nullable=True))
    op.add_column(NEW, sa.Column("account_ref", sa.String(), nullable=True))
    op.add_column(NEW, sa.Column("category", sa.String(), nullable=True))
    op.execute(f"UPDATE {NEW} SET source_ref = statement_id::text")
    op.alter_column(NEW, "statement_id", existing_type=sa.Uuid(), nullable=True)
    op.create_index(f"ix_{NEW}_owner_source", NEW, ["owner_id", "source"], unique=False)


def downgrade() -> None:
    """Rows from other sources have no statement, so the downgrade drops them."""
    op.drop_index(f"ix_{NEW}_owner_source", table_name=NEW)
    op.execute(f"DELETE FROM {NEW} WHERE statement_id IS NULL")
    op.alter_column(NEW, "statement_id", existing_type=sa.Uuid(), nullable=False)
    op.drop_column(NEW, "category")
    op.drop_column(NEW, "account_ref")
    op.drop_column(NEW, "source_ref")
    op.drop_column(NEW, "source")
    op.execute(f"ALTER INDEX ix_{NEW}_statement_id RENAME TO ix_{OLD}_statement_id")
    op.execute(f"ALTER INDEX ix_{NEW}_owner_posted RENAME TO ix_{OLD}_owner_posted")
    op.execute(
        f"ALTER TABLE {NEW} RENAME CONSTRAINT uq_{NEW}_owner_fingerprint "
        f"TO uq_{OLD}_owner_fingerprint"
    )
    op.execute(
        f"ALTER TABLE {NEW} RENAME CONSTRAINT fk_{NEW}_statement_id_statements "
        f"TO fk_{OLD}_statement_id_statements"
    )
    op.execute(f"ALTER TABLE {NEW} RENAME CONSTRAINT pk_{NEW} TO pk_{OLD}")
    op.rename_table(NEW, OLD)
