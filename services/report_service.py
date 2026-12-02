"""Excel and PDF report generation for the admin dashboard."""

from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import func

from extensions import db
from models.booking import Booking
from models.parking_slot import ParkingSlot
from models.user import User
from models.vehicle import Vehicle


def _summary():
    today = date.today()

    total_revenue = (
        db.session.query(func.sum(Booking.parking_fee))
        .filter(Booking.payment_status == "Paid")
        .scalar()
        or 0
    )

    today_revenue = (
        db.session.query(func.sum(Booking.parking_fee))
        .filter(
            Booking.payment_status == "Paid",
            Booking.booking_date == today,
        )
        .scalar()
        or 0
    )

    return [
        ("Generated at", datetime.now().strftime("%d-%m-%Y %H:%M")),
        ("Total users", User.query.count()),
        ("Total vehicles", Vehicle.query.count()),
        ("Total bookings", Booking.query.count()),
        ("Total revenue (Rs.)", float(total_revenue)),
        ("Today's revenue (Rs.)", float(today_revenue)),
        (
            "Available slots",
            ParkingSlot.query.filter_by(status="Available").count(),
        ),
        (
            "Reserved slots",
            ParkingSlot.query.filter_by(status="Reserved").count(),
        ),
        (
            "Occupied slots",
            ParkingSlot.query.filter_by(status="Occupied").count(),
        ),
    ]


def _booking_rows():
    bookings = Booking.query.order_by(Booking.id.desc()).all()
    rows = []

    for booking in bookings:
        rows.append([
            booking.id,
            booking.user.name if booking.user else "",
            booking.user.email if booking.user else "",
            booking.vehicle.vehicle_number if booking.vehicle else "",
            booking.slot.slot_number if booking.slot else "",
            (
                booking.entry_time.strftime("%d-%m-%Y %H:%M")
                if booking.entry_time else ""
            ),
            (
                booking.exit_time.strftime("%d-%m-%Y %H:%M")
                if booking.exit_time else ""
            ),
            booking.status or "",
            booking.payment_status or "",
            float(booking.parking_fee or 0),
            booking.payment_id or "",
        ])

    return rows


def _vehicle_rows():
    vehicles = Vehicle.query.order_by(Vehicle.id).all()

    return [
        [
            vehicle.id,
            vehicle.owner.name if vehicle.owner else "",
            vehicle.owner.email if vehicle.owner else "",
            vehicle.vehicle_number,
            vehicle.vehicle_type,
            vehicle.brand,
            vehicle.model,
            vehicle.color,
            vehicle.rfid_uid or "",
        ]
        for vehicle in vehicles
    ]


def _slot_rows():
    slots = ParkingSlot.query.order_by(ParkingSlot.slot_number).all()

    return [
        [
            slot.id,
            slot.slot_number,
            slot.floor,
            slot.slot_type,
            slot.status,
        ]
        for slot in slots
    ]


def _style_header(ws, row_number, columns):
    fill = PatternFill(
        start_color="1F2937",
        end_color="1F2937",
        fill_type="solid",
    )
    font = Font(color="FFFFFF", bold=True)
    thin = Side(style="thin", color="D1D5DB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for column in range(1, columns + 1):
        cell = ws.cell(row=row_number, column=column)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center")
        cell.border = border


def _autosize(ws, minimum=10, maximum=42):
    for column_cells in ws.columns:
        length = max(
            len(str(cell.value)) if cell.value is not None else 0
            for cell in column_cells
        )
        letter = get_column_letter(column_cells[0].column)
        ws.column_dimensions[letter].width = min(
            maximum, max(minimum, length + 2)
        )


def build_excel_report():
    workbook = Workbook()

    summary_sheet = workbook.active
    summary_sheet.title = "Summary"
    summary_sheet["A1"] = "SmartPark AI - System Report"
    summary_sheet["A1"].font = Font(size=16, bold=True, color="1F2937")
    summary_sheet.merge_cells("A1:B1")

    row = 3

    for label, value in _summary():
        summary_sheet.cell(row=row, column=1, value=label).font = Font(
            bold=True
        )
        summary_sheet.cell(row=row, column=2, value=value)
        row += 1

    _autosize(summary_sheet, minimum=18, maximum=40)

    bookings_sheet = workbook.create_sheet("Bookings")
    booking_headers = [
        "ID",
        "User",
        "Email",
        "Vehicle",
        "Slot",
        "Entry Time",
        "Exit Time",
        "Status",
        "Payment Status",
        "Fee (Rs.)",
        "Payment ID",
    ]
    bookings_sheet.append(booking_headers)
    _style_header(bookings_sheet, 1, len(booking_headers))

    for booking_row in _booking_rows():
        bookings_sheet.append(booking_row)

    bookings_sheet.freeze_panes = "A2"
    bookings_sheet.auto_filter.ref = bookings_sheet.dimensions
    _autosize(bookings_sheet)

    vehicles_sheet = workbook.create_sheet("Vehicles")
    vehicle_headers = [
        "ID",
        "Owner",
        "Owner Email",
        "Vehicle Number",
        "Type",
        "Brand",
        "Model",
        "Color",
        "RFID UID",
    ]
    vehicles_sheet.append(vehicle_headers)
    _style_header(vehicles_sheet, 1, len(vehicle_headers))

    for vehicle_row in _vehicle_rows():
        vehicles_sheet.append(vehicle_row)

    vehicles_sheet.freeze_panes = "A2"
    vehicles_sheet.auto_filter.ref = vehicles_sheet.dimensions
    _autosize(vehicles_sheet)

    slots_sheet = workbook.create_sheet("Parking Slots")
    slot_headers = ["ID", "Slot Number", "Floor", "Type", "Status"]
    slots_sheet.append(slot_headers)
    _style_header(slots_sheet, 1, len(slot_headers))

    for slot_row in _slot_rows():
        slots_sheet.append(slot_row)

    slots_sheet.freeze_panes = "A2"
    slots_sheet.auto_filter.ref = slots_sheet.dimensions
    _autosize(slots_sheet)

    stream = BytesIO()
    workbook.save(stream)
    stream.seek(0)
    return stream


def build_pdf_report():
    stream = BytesIO()

    document = SimpleDocTemplate(
        stream,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title="SmartPark AI System Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=18,
        spaceAfter=8,
    )
    small_style = ParagraphStyle(
        "SmallCell",
        parent=styles["Normal"],
        fontSize=7,
        leading=9,
    )

    story = [
        Paragraph("SmartPark AI - System Report", title_style),
        Paragraph(
            "Generated at {}".format(
                datetime.now().strftime("%d-%m-%Y %H:%M")
            ),
            styles["Normal"],
        ),
        Spacer(1, 8),
    ]

    summary_table = Table(
        [[label, str(value)] for label, value in _summary()],
        colWidths=[70 * mm, 70 * mm],
    )
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F3F4F6")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 14))

    story.append(Paragraph("Latest Bookings", styles["Heading2"]))

    booking_headers = [
        "ID",
        "User",
        "Vehicle",
        "Slot",
        "Entry",
        "Exit",
        "Status",
        "Payment",
        "Fee (Rs.)",
    ]

    booking_data = [booking_headers]

    for row in _booking_rows()[:100]:
        booking_data.append([
            Paragraph(str(row[0]), small_style),
            Paragraph(str(row[1]), small_style),
            Paragraph(str(row[3]), small_style),
            Paragraph(str(row[4]), small_style),
            Paragraph(str(row[5]), small_style),
            Paragraph(str(row[6]), small_style),
            Paragraph(str(row[7]), small_style),
            Paragraph(str(row[8]), small_style),
            Paragraph(str(row[9]), small_style),
        ])

    booking_table = Table(
        booking_data,
        repeatRows=1,
        colWidths=[
            12 * mm,
            38 * mm,
            30 * mm,
            18 * mm,
            30 * mm,
            30 * mm,
            22 * mm,
            22 * mm,
            20 * mm,
        ],
    )
    booking_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D1D5DB")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#F9FAFB")]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))

    story.append(booking_table)

    if len(_booking_rows()) > 100:
        story.append(Spacer(1, 6))
        story.append(Paragraph(
            "Showing the latest 100 bookings. Use the Excel export for the "
            "complete history.",
            styles["Italic"],
        ))

    document.build(story)
    stream.seek(0)
    return stream
