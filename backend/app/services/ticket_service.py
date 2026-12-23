from io import BytesIO

import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def generate_ticket_pdf(
    booking_ref: str,
    guest_name: str,
    guest_age: int,
    guest_email: str,
    guest_phone: str,
    pax_count: int,
    experience_title: str,
    trip_date: str,
    reporting_time: str,
    departure_time: str,
    vehicle_name: str,
    registration_no: str,
    seats: list[str],
    total_amount: str,
) -> bytes:
    """Render a Vista Dome boarding pass PDF with embedded QR code."""
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    # Header band
    c.setFillColorRGB(0.11, 0.15, 0.23)  # Deep indigo
    c.rect(0, height - 38 * mm, width, 38 * mm, fill=1, stroke=0)

    c.setFillColorRGB(0.97, 0.94, 0.90)  # Warm sand
    c.setFont("Helvetica-Bold", 16)
    c.drawString(20 * mm, height - 18 * mm, "LALLOOJI & SONS — VISTA DOME EXPERIENCES")
    c.setFont("Helvetica", 10)
    c.drawString(20 * mm, height - 26 * mm, "Rann Utsav, Dhordo | Official Boarding Pass")

    # Booking details
    y = height - 55 * mm
    c.setFillColorRGB(0.1, 0.1, 0.1)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(20 * mm, y, f"Booking Reference: {booking_ref}")

    y -= 10 * mm
    c.setFont("Helvetica", 11)
    details = [
        ("Guest Name", f"{guest_name} (Age {guest_age})"),
        ("Email", guest_email),
        ("Phone", f"+91 {guest_phone}"),
        ("Passengers (Pax)", str(pax_count)),
        ("Experience", experience_title),
        ("Trip Date", trip_date),
        ("Reporting / Departure", f"{reporting_time} / {departure_time}"),
        ("Vehicle", f"{vehicle_name} ({registration_no})"),
        ("Seat Numbers", ", ".join(seats)),
        ("Total Paid (incl. 5% GST)", f"INR {total_amount}"),
    ]
    for label, value in details:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(20 * mm, y, f"{label}:")
        c.setFont("Helvetica", 10)
        c.drawString(72 * mm, y, str(value))
        y -= 7.5 * mm

    # QR Code
    qr_img = qrcode.make(f"LJS|{booking_ref}|{trip_date}|{','.join(seats)}")
    qr_buf = BytesIO()
    qr_img.save(qr_buf, format="PNG")
    qr_buf.seek(0)
    c.drawImage(ImageReader(qr_buf), width - 60 * mm, height - 105 * mm, 40 * mm, 40 * mm)

    # Footer policy
    c.setFont("Helvetica-Oblique", 9)
    c.setFillColorRGB(0.45, 0.25, 0.15)
    c.drawString(
        20 * mm,
        25 * mm,
        "Policy: Confirmed bookings are strictly non-refundable and non-cancellable.",
    )
    c.showPage()
    c.save()
    return buffer.getvalue()
