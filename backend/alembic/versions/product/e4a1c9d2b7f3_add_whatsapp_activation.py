"""add whatsapp activation and business numbers

Revision ID: e4a1c9d2b7f3
Revises: d6a5238af8a9
Create Date: 2026-11-29 20:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e4a1c9d2b7f3"
down_revision: str | Sequence[str] | None = "d6a5238af8a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Rows that exist today were already receiving messages, so they start active.
    op.add_column(
        "whatsapp_phones",
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
    )
    op.add_column("whatsapp_phones", sa.Column("kapso_session_id", sa.String(length=64)))
    op.add_column("whatsapp_phones", sa.Column("activation_code", sa.String(length=32)))
    op.add_column("whatsapp_phones", sa.Column("activation_link", sa.String(length=512)))
    op.add_column(
        "whatsapp_phones",
        sa.Column("activation_expires_at", sa.DateTime(timezone=True)),
    )
    op.add_column("whatsapp_phones", sa.Column("activated_at", sa.DateTime(timezone=True)))
    # Own WhatsApp Business numbers connected through a Kapso setup link (Meta signup).
    op.add_column(
        "whatsapp_phones",
        sa.Column("mode", sa.String(length=16), server_default="sandbox", nullable=False),
    )
    op.add_column("whatsapp_phones", sa.Column("phone_number_id", sa.String(length=64)))
    op.add_column("whatsapp_phones", sa.Column("webhook_id", sa.String(length=64)))
    op.create_unique_constraint(
        op.f("uq_whatsapp_phones_phone_number_id"), "whatsapp_phones", ["phone_number_id"]
    )
    op.create_table(
        "whatsapp_business_setups",
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("kapso_customer_id", sa.String(length=64), nullable=False),
        sa.Column("setup_link_id", sa.String(length=64)),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("owner_id", name=op.f("pk_whatsapp_business_setups")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("whatsapp_business_setups")
    op.drop_constraint(
        op.f("uq_whatsapp_phones_phone_number_id"), "whatsapp_phones", type_="unique"
    )
    op.drop_column("whatsapp_phones", "webhook_id")
    op.drop_column("whatsapp_phones", "phone_number_id")
    op.drop_column("whatsapp_phones", "mode")
    op.drop_column("whatsapp_phones", "activated_at")
    op.drop_column("whatsapp_phones", "activation_expires_at")
    op.drop_column("whatsapp_phones", "activation_link")
    op.drop_column("whatsapp_phones", "activation_code")
    op.drop_column("whatsapp_phones", "kapso_session_id")
    op.drop_column("whatsapp_phones", "status")
