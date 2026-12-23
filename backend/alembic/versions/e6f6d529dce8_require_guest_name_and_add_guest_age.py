"""require_guest_name_and_add_guest_age

Revision ID: e6f6d529dce8
Revises: d98c19a2ebba
Create Date: 2026-12-23 14:44:30.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e6f6d529dce8"
down_revision: str | Sequence[str] | None = "d98c19a2ebba"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Make guest_name required and add guest_age column to bookings."""
    op.execute("UPDATE bookings SET guest_name = 'Guest' WHERE guest_name IS NULL")
    op.alter_column("bookings", "guest_name", existing_type=sa.String(length=150), nullable=False)
    op.add_column(
        "bookings",
        sa.Column("guest_age", sa.Integer(), server_default=sa.text("18"), nullable=False),
    )
    op.alter_column("bookings", "guest_age", server_default=None)


def downgrade() -> None:
    """Drop guest_age and restore nullable guest_name on bookings."""
    op.drop_column("bookings", "guest_age")
    op.alter_column("bookings", "guest_name", existing_type=sa.String(length=150), nullable=True)
