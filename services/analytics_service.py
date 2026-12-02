"""Dashboard analytics and simple predictive insights.

The calculations are deterministic and use the existing booking, entry,
vehicle and slot tables. No external AI service is required, so the admin
dashboard still works when Gemini is unavailable.
"""

from datetime import date, datetime, timedelta

from sqlalchemy import func

from extensions import db
from models.booking import Booking
from models.entry_log import EntryLog
from models.parking_slot import ParkingSlot
from models.vehicle import Vehicle


def _pct(value):
    return round(float(value or 0), 1)


def _daily_totals(today):
    labels = []
    bookings = []
    revenue = []

    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        labels.append(day.strftime("%d %b"))
        bookings.append(
            Booking.query.filter(Booking.booking_date == day).count()
        )
        revenue.append(
            float(
                db.session.query(func.sum(Booking.parking_fee))
                .filter(
                    Booking.booking_date == day,
                    Booking.payment_status == "Paid",
                )
                .scalar()
                or 0
            )
        )

    return labels, bookings, revenue


def _peak_hour():
    since = datetime.now() - timedelta(days=30)
    logs = EntryLog.query.filter(EntryLog.entry_time >= since).all()

    if not logs:
        return None

    counts = {}

    for log in logs:
        hour = log.entry_time.hour
        counts[hour] = counts.get(hour, 0) + 1

    return max(counts, key=counts.get)


def _average_duration_hours():
    bookings = (
        Booking.query
        .filter(
            Booking.entry_time.isnot(None),
            Booking.exit_time.isnot(None),
        )
        .all()
    )

    if not bookings:
        return 0.0

    total = 0.0

    for booking in bookings:
        seconds = (booking.exit_time - booking.entry_time).total_seconds()

        if seconds > 0:
            total += seconds / 3600

    return round(total / len(bookings), 1)


def _top_slots():
    rows = (
        db.session.query(
            Booking.slot_id,
            func.count(Booking.id).label("total"),
        )
        .filter(Booking.slot_id.isnot(None))
        .group_by(Booking.slot_id)
        .order_by(func.count(Booking.id).desc())
        .limit(5)
        .all()
    )

    result = []

    for slot_id, total in rows:
        slot = db.session.get(ParkingSlot, slot_id)

        if slot is not None:
            result.append({
                "slot_number": slot.slot_number,
                "bookings": int(total),
            })

    return result


def _vehicle_types():
    rows = (
        db.session.query(
            Vehicle.vehicle_type,
            func.count(Vehicle.id),
        )
        .group_by(Vehicle.vehicle_type)
        .order_by(func.count(Vehicle.id).desc())
        .all()
    )

    return {
        "labels": [row[0] or "Unknown" for row in rows],
        "values": [int(row[1]) for row in rows],
    }


def build_dashboard_analytics():
    today = date.today()

    total_slots = ParkingSlot.query.count()
    available_slots = ParkingSlot.query.filter_by(
        status="Available"
    ).count()
    reserved_slots = ParkingSlot.query.filter_by(
        status="Reserved"
    ).count()
    occupied_slots = ParkingSlot.query.filter_by(
        status="Occupied"
    ).count()

    active_bookings = Booking.query.filter(
        Booking.status.in_(["Booked", "Reserved"])
    ).count()

    occupancy_rate = (
        ((reserved_slots + occupied_slots) / total_slots) * 100
        if total_slots else 0
    )

    labels, daily_bookings, daily_revenue = _daily_totals(today)

    last_three = sum(daily_revenue[-3:])
    previous_three = sum(daily_revenue[-6:-3])

    if previous_three > 0:
        revenue_trend_pct = (
            (last_three - previous_three) / previous_three
        ) * 100
    elif last_three > 0:
        revenue_trend_pct = 100.0
    else:
        revenue_trend_pct = 0.0

    average_daily_bookings = sum(daily_bookings) / len(daily_bookings)
    booking_trend = (
        (sum(daily_bookings[-3:]) - sum(daily_bookings[-6:-3])) / 3
    )
    predicted_bookings = max(
        0,
        round(average_daily_bookings + (booking_trend * 0.5)),
    )

    predicted_occupancy = min(
        100,
        max(
            0,
            round(occupancy_rate * (1 + (revenue_trend_pct / 100))),
        ),
    )

    peak_hour = _peak_hour()
    peak_hour_label = (
        "{:02d}:00 - {:02d}:00".format(
            peak_hour, (peak_hour + 1) % 24
        )
        if peak_hour is not None else "No entry data yet"
    )

    vehicle_types = _vehicle_types()
    top_slots = _top_slots()
    average_duration = _average_duration_hours()

    insights = []

    if occupancy_rate >= 80:
        insights.append(
            "Occupancy is {:.0f}%. Consider dynamic pricing or opening "
            "overflow slots to reduce congestion.".format(occupancy_rate)
        )
    elif occupancy_rate <= 40:
        insights.append(
            "Occupancy is only {:.0f}%. Run a promotion or advertise "
            "available slots to improve utilization.".format(occupancy_rate)
        )
    else:
        insights.append(
            "Occupancy is balanced at {:.0f}%. Current capacity looks "
            "healthy.".format(occupancy_rate)
        )

    if peak_hour is not None:
        insights.append(
            "Peak entry time is {}. Add staff or automate gate checks "
            "around this window.".format(peak_hour_label)
        )

    if vehicle_types["labels"]:
        insights.append(
            "Most registered vehicles are {} ({} of {}). Ensure enough "
            "compatible slots are available.".format(
                vehicle_types["labels"][0],
                vehicle_types["values"][0],
                sum(vehicle_types["values"]),
            )
        )

    if revenue_trend_pct > 5:
        insights.append(
            "Revenue is trending up by {:.1f}% over the last three days. "
            "Demand is increasing.".format(revenue_trend_pct)
        )
    elif revenue_trend_pct < -5:
        insights.append(
            "Revenue is down {:.1f}% over the last three days. Consider "
            "targeted offers for low-demand hours.".format(
                abs(revenue_trend_pct)
            )
        )
    else:
        insights.append(
            "Revenue is stable compared with the previous three days."
        )

    if top_slots:
        insights.append(
            "Slot {} is the most used slot with {} bookings. Keep it "
            "clear and well maintained.".format(
                top_slots[0]["slot_number"],
                top_slots[0]["bookings"],
            )
        )

    insights.append(
        "Forecast: about {} bookings tomorrow, with predicted occupancy "
        "near {}%.".format(predicted_bookings, predicted_occupancy)
    )

    return {
        "total_slots": total_slots,
        "available_slots": available_slots,
        "reserved_slots": reserved_slots,
        "occupied_slots": occupied_slots,
        "active_bookings": active_bookings,
        "occupancy_rate": _pct(occupancy_rate),
        "predicted_occupancy": _pct(predicted_occupancy),
        "predicted_bookings": predicted_bookings,
        "average_duration_hours": average_duration,
        "peak_hour": peak_hour,
        "peak_hour_label": peak_hour_label,
        "revenue_trend_pct": _pct(revenue_trend_pct),
        "daily_labels": labels,
        "daily_bookings": daily_bookings,
        "daily_revenue": daily_revenue,
        "vehicle_types": vehicle_types,
        "top_slots": top_slots,
        "insights": insights,
    }
