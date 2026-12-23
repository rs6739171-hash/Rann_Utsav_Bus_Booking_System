"""remove_guest_login_add_booking_contact

Revision ID: d98c19a2ebba
Revises: 03438b6260ab
Create Date: 2026-12-23 12:52:30.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d98c19a2ebba"
down_revision: str | Sequence[str] | None = "03438b6260ab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add direct guest contact fields & ticket_token to bookings, backfill, and drop guests."""
    op.add_column("bookings", sa.Column("guest_name", sa.String(length=150), nullable=True))
    op.add_column("bookings", sa.Column("guest_email", sa.String(length=255), nullable=True))
    op.add_column("bookings", sa.Column("guest_phone", sa.String(length=20), nullable=True))
    op.add_column(
        "bookings",
        sa.Column("pax_count", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )
    op.add_column(
        "bookings",
        sa.Column("ticket_token", postgresql.UUID(as_uuid=True), nullable=True),
    )

    op.execute(
        """
        UPDATE bookings AS b
        SET
            guest_name = g.full_name,
            guest_email = COALESCE(g.email, ''),
            guest_phone = g.phone,
            pax_count = b.seat_count,
            ticket_token = gen_random_uuid()
        FROM guests AS g
        WHERE b.guest_id = g.id
        """
    )

    op.alter_column("bookings", "guest_email", existing_type=sa.String(length=255), nullable=False)
    op.alter_column("bookings", "guest_phone", existing_type=sa.String(length=20), nullable=False)
    op.alter_column(
        "bookings",
        "ticket_token",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )

    op.create_index(op.f("ix_bookings_guest_email"), "bookings", ["guest_email"], unique=False)
    op.create_index(op.f("ix_bookings_guest_phone"), "bookings", ["guest_phone"], unique=False)
    op.create_index(op.f("ix_bookings_ticket_token"), "bookings", ["ticket_token"], unique=True)

    op.drop_constraint("bookings_guest_id_fkey", "bookings", type_="foreignkey")
    op.drop_index(op.f("ix_bookings_guest_id"), table_name="bookings")
    op.drop_column("bookings", "guest_id")
    op.drop_column("bookings", "room_number_snapshot")

    op.drop_index(op.f("ix_guests_phone"), table_name="guests")
    op.drop_index(op.f("ix_guests_email"), table_name="guests")
    op.drop_table("guests")


def downgrade() -> None:
    """Restore guests table and guest_id on bookings."""
    op.create_table(
        "guests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("room_number", sa.String(length=50), nullable=True),
        sa.Column("is_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_guests_email"), "guests", ["email"], unique=False)
    op.create_index(op.f("ix_guests_phone"), "guests", ["phone"], unique=False)

    op.add_column("bookings", sa.Column("room_number_snapshot", sa.String(length=50), nullable=True))
    op.add_column("bookings", sa.Column("guest_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_bookings_guest_id"), "bookings", ["guest_id"], unique=False)
    op.create_foreign_key(
        "bookings_guest_id_fkey",
        "bookings",
        "guests",
        ["guest_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.drop_index(op.f("ix_bookings_ticket_token"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_guest_phone"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_guest_email"), table_name="bookings")
    op.drop_column("bookings", "ticket_token")
    op.drop_column("bookings", "pax_count")
    op.drop_column("bookings", "guest_phone")
    op.drop_column("bookings", "guest_email")
    op.drop_column("bookings", "guest_name")
