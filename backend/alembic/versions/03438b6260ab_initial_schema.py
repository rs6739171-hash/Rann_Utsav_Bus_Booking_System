"""initial_schema

Revision ID: 03438b6260ab
Revises:
Create Date: 2026-12-23 12:02:41.735645

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "03438b6260ab"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "vehicle_type",
            sa.Enum("BUS", "TEMPO_TRAVELLER", "CAR", "OTHERS", name="vehicle_type_enum"),
            nullable=False,
        ),
        sa.Column("custom_type_label", sa.String(length=100), nullable=True),
        sa.Column("registration_no", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("total_seats", sa.Integer(), nullable=False),
        sa.Column("seat_numbers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("layout_config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("total_seats > 0", name="ck_vehicles_total_seats_positive"),
        sa.CheckConstraint(
            "vehicle_type != 'OTHERS' OR custom_type_label IS NOT NULL",
            name="ck_vehicles_custom_type_label",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("registration_no"),
    )

    op.create_table(
        "experiences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "code",
            sa.Enum(
                "DHOLAVIRA_AM",
                "DHOLAVIRA_PM",
                "WHITE_RANN_SUNSET",
                name="experience_code_enum",
            ),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("base_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "gst_percent",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("5.00"),
            nullable=False,
        ),
        sa.Column("reporting_time", sa.String(length=50), nullable=False),
        sa.Column("departure_time", sa.String(length=50), nullable=False),
        sa.Column("inclusions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )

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

    op.create_table(
        "admins",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum("SUPER_ADMIN", "TRAVEL_DESK", name="admin_role_enum"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("actor_type", sa.String(length=50), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_audit_logs_action"), "audit_logs", ["action"], unique=False)
    op.create_index(op.f("ix_audit_logs_actor_id"), "audit_logs", ["actor_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_actor_type"), "audit_logs", ["actor_type"], unique=False)
    op.create_index(op.f("ix_audit_logs_created_at"), "audit_logs", ["created_at"], unique=False)
    op.create_index(op.f("ix_audit_logs_entity_id"), "audit_logs", ["entity_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_entity_type"), "audit_logs", ["entity_type"], unique=False)

    op.create_table(
        "trip_schedules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("trip_date", sa.Date(), nullable=False),
        sa.Column("experience_id", sa.Integer(), nullable=False),
        sa.Column("vehicle_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("OPEN", "SOLD_OUT", "CANCELLED", name="trip_status_enum"),
            server_default=sa.text("'OPEN'"),
            nullable=False,
        ),
        sa.Column("booked_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["experience_id"], ["experiences.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "trip_date",
            "experience_id",
            "vehicle_id",
            name="uq_trip_schedules_date_exp_vehicle",
        ),
    )
    op.create_index(
        op.f("ix_trip_schedules_experience_id"),
        "trip_schedules",
        ["experience_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_trip_schedules_trip_date"),
        "trip_schedules",
        ["trip_date"],
        unique=False,
    )
    op.create_index(
        op.f("ix_trip_schedules_vehicle_id"),
        "trip_schedules",
        ["vehicle_id"],
        unique=False,
    )

    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("booking_ref", sa.String(length=32), nullable=False),
        sa.Column("guest_id", sa.Integer(), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=False),
        sa.Column("room_number_snapshot", sa.String(length=50), nullable=True),
        sa.Column("seat_count", sa.Integer(), nullable=False),
        sa.Column("base_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("gst_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "non_refundable_accepted",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING_PAYMENT",
                "CONFIRMED",
                "CANCELLED_BY_ADMIN",
                "EXPIRED",
                name="booking_status_enum",
            ),
            server_default=sa.text("'PENDING_PAYMENT'"),
            nullable=False,
        ),
        sa.Column("lock_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["guest_id"], ["guests.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["schedule_id"], ["trip_schedules.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("booking_ref"),
    )
    op.create_index(op.f("ix_bookings_guest_id"), "bookings", ["guest_id"], unique=False)
    op.create_index(op.f("ix_bookings_schedule_id"), "bookings", ["schedule_id"], unique=False)
    op.create_index(op.f("ix_bookings_status"), "bookings", ["status"], unique=False)

    op.create_table(
        "booking_seats",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=False),
        sa.Column("seat_number", sa.String(length=16), nullable=False),
        sa.Column("passenger_name", sa.String(length=150), nullable=True),
        sa.Column(
            "status",
            sa.Enum("LOCKED", "CONFIRMED", "RELEASED", name="seat_status_enum"),
            server_default=sa.text("'LOCKED'"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["schedule_id"], ["trip_schedules.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_booking_seats_booking_id"),
        "booking_seats",
        ["booking_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_booking_seats_schedule_id"),
        "booking_seats",
        ["schedule_id"],
        unique=False,
    )
    op.create_index(
        "uq_booking_seats_active_seat",
        "booking_seats",
        ["schedule_id", "seat_number"],
        unique=True,
        postgresql_where=sa.text("status IN ('LOCKED', 'CONFIRMED')"),
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=False),
        sa.Column("razorpay_order_id", sa.String(length=100), nullable=False),
        sa.Column("razorpay_payment_id", sa.String(length=100), nullable=True),
        sa.Column("razorpay_signature", sa.String(length=255), nullable=True),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("method", sa.String(length=50), nullable=True),
        sa.Column(
            "status",
            sa.Enum("CREATED", "CAPTURED", "FAILED", name="payment_status_enum"),
            server_default=sa.text("'CREATED'"),
            nullable=False,
        ),
        sa.Column("raw_webhook_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("razorpay_order_id"),
    )
    op.create_index(op.f("ix_payments_booking_id"), "payments", ["booking_id"], unique=False)
    op.create_index(
        op.f("ix_payments_razorpay_payment_id"),
        "payments",
        ["razorpay_payment_id"],
        unique=False,
    )

    op.create_table(
        "refunds",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=False),
        sa.Column("payment_id", sa.Integer(), nullable=True),
        sa.Column(
            "refund_mode",
            sa.Enum("RAZORPAY_ONLINE", "CASH", name="refund_mode_enum"),
            nullable=False,
        ),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("razorpay_refund_id", sa.String(length=100), nullable=True),
        sa.Column("cash_receipt_no", sa.String(length=64), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("processed_by_admin_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("INITIATED", "PROCESSED", "FAILED", name="refund_status_enum"),
            server_default=sa.text("'INITIATED'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["processed_by_admin_id"],
            ["admins.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_refunds_booking_id"), "refunds", ["booking_id"], unique=False)
    op.create_index(op.f("ix_refunds_payment_id"), "refunds", ["payment_id"], unique=False)
    op.create_index(
        op.f("ix_refunds_processed_by_admin_id"),
        "refunds",
        ["processed_by_admin_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_refunds_processed_by_admin_id"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_payment_id"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_booking_id"), table_name="refunds")
    op.drop_table("refunds")

    op.drop_index(op.f("ix_payments_razorpay_payment_id"), table_name="payments")
    op.drop_index(op.f("ix_payments_booking_id"), table_name="payments")
    op.drop_table("payments")

    op.drop_index("uq_booking_seats_active_seat", table_name="booking_seats")
    op.drop_index(op.f("ix_booking_seats_schedule_id"), table_name="booking_seats")
    op.drop_index(op.f("ix_booking_seats_booking_id"), table_name="booking_seats")
    op.drop_table("booking_seats")

    op.drop_index(op.f("ix_bookings_status"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_schedule_id"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_guest_id"), table_name="bookings")
    op.drop_table("bookings")

    op.drop_index(op.f("ix_trip_schedules_vehicle_id"), table_name="trip_schedules")
    op.drop_index(op.f("ix_trip_schedules_trip_date"), table_name="trip_schedules")
    op.drop_index(op.f("ix_trip_schedules_experience_id"), table_name="trip_schedules")
    op.drop_table("trip_schedules")

    op.drop_index(op.f("ix_audit_logs_entity_type"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_entity_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_created_at"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_actor_type"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_actor_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_action"), table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_table("admins")

    op.drop_index(op.f("ix_guests_phone"), table_name="guests")
    op.drop_index(op.f("ix_guests_email"), table_name="guests")
    op.drop_table("guests")

    op.drop_table("experiences")
    op.drop_table("vehicles")

    op.execute("DROP TYPE IF EXISTS refund_status_enum")
    op.execute("DROP TYPE IF EXISTS refund_mode_enum")
    op.execute("DROP TYPE IF EXISTS payment_status_enum")
    op.execute("DROP TYPE IF EXISTS seat_status_enum")
    op.execute("DROP TYPE IF EXISTS booking_status_enum")
    op.execute("DROP TYPE IF EXISTS admin_role_enum")
    op.execute("DROP TYPE IF EXISTS trip_status_enum")
    op.execute("DROP TYPE IF EXISTS experience_code_enum")
    op.execute("DROP TYPE IF EXISTS vehicle_type_enum")
