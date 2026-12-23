from app.models import Base, BookingSeat


def test_all_expected_tables_registered() -> None:
    expected = {
        "vehicles",
        "experiences",
        "trip_schedules",
        "guests",
        "admins",
        "bookings",
        "booking_seats",
        "payments",
        "refunds",
        "audit_logs",
    }
    assert expected == set(Base.metadata.tables.keys())


def test_booking_seats_partial_unique_index() -> None:
    indexes = {idx.name: idx for idx in BookingSeat.__table__.indexes}
    assert "uq_booking_seats_active_seat" in indexes
    idx = indexes["uq_booking_seats_active_seat"]
    assert idx.unique is True
    assert [col.name for col in idx.columns] == ["schedule_id", "seat_number"]
    assert "LOCKED" in str(idx.dialect_options["postgresql"]["where"])
    assert "CONFIRMED" in str(idx.dialect_options["postgresql"]["where"])
