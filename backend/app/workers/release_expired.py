import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models import Booking, BookingSeat, BookingStatus, SeatStatus

logger = logging.getLogger(__name__)


async def release_expired_locks_with_session(db: AsyncSession) -> int:
    """Expire PENDING_PAYMENT bookings past lock_expires_at and release their seats."""
    now = datetime.now(UTC)
    expired_bookings = list(
        (
            await db.execute(
                select(Booking).where(
                    Booking.status == BookingStatus.PENDING_PAYMENT,
                    Booking.lock_expires_at.is_not(None),
                    Booking.lock_expires_at < now,
                )
            )
        ).scalars().all()
    )
    if not expired_bookings:
        return 0

    booking_ids = [b.id for b in expired_bookings]
    for booking in expired_bookings:
        booking.status = BookingStatus.EXPIRED

    seat_rows = (
        await db.execute(
            select(BookingSeat).where(
                BookingSeat.booking_id.in_(booking_ids),
                BookingSeat.status == SeatStatus.LOCKED,
            )
        )
    ).scalars().all()
    for seat in seat_rows:
        seat.status = SeatStatus.RELEASED

    await db.commit()
    logger.info("Released %d expired booking locks.", len(expired_bookings))
    return len(expired_bookings)


async def release_expired_locks() -> int:
    """Scheduled job entrypoint to release expired seat locks."""
    async with AsyncSessionLocal() as session:
        return await release_expired_locks_with_session(session)
