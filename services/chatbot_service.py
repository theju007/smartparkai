"""SmartPark AI Assistant - intent detection, verified data context and
Gemini response generation.

Pipeline (same as the public API endpoint):
    user message
    -> detect intent
    -> retrieve verified data from the database / parking_service
    -> build structured context
    -> ask Gemini to generate the natural-language reply
Gemini is ONLY the language layer. All parking facts come from the DB.
"""

import json
import re
from datetime import datetime

from services import parking_service

# --------------------------------------------------------------------------
# Intent detection (deterministic keyword rules - fast, free, reliable)
# --------------------------------------------------------------------------

AVAILABLE_SLOTS = "AVAILABLE_SLOTS"
SLOT_STATUS = "SLOT_STATUS"
PRICE_QUERY = "PRICE_QUERY"
BOOKING_HELP = "BOOKING_HELP"
MY_BOOKING = "MY_BOOKING"
PAYMENT_STATUS = "PAYMENT_STATUS"
QR_CODE = "QR_CODE"
RFID_HELP = "RFID_HELP"
VEHICLE_HELP = "VEHICLE_HELP"
IOT_STATUS = "IOT_STATUS"
RECOMMENDATION = "RECOMMENDATION"
GENERAL_PROJECT_HELP = "GENERAL_PROJECT_HELP"
UNKNOWN = "UNKNOWN"


_PRICE_PATTERNS = [
    r"price", r"\bcost\b", r"\brate\b", r"\bfee\b", r"charge",
    r"how much", r"rupees", r"\b₹\b", r"\binr\b", r"\bhours?\b.*\bcost",
    r"parking for \d", r"what about \d",
]

_INTENT_RULES = [
    (RECOMMENDATION, [
        r"suggest.*slot", r"recommend.*slot", r"which slot.*(?:best|good)",
        r"need a slot", r"want.*slot", r"find.*slot", r"pick.*slot",
        r"from \d{1,2}.*to \d{1,2}", r"between \d{1,2}.*and \d{1,2}",
    ]),
    (AVAILABLE_SLOTS, [
        r"available slot", r"free slot", r"which slot", r"show.*slot",
        r"slot.*available", r"how many.*slot", r"any slot",
        r"is there.*(?:parking|space|slot)",
    ]),
    (PRICE_QUERY, _PRICE_PATTERNS),
    (SLOT_STATUS, [
        r"slot\s+[a-zA-Z]{0,3}\d", r"\b[a-zA-Z]\d{1,4}\b",
        r"is\s+[a-z]\d", r"\d{3,4}.*(?:available|free|occupied)",
    ]),
    (PAYMENT_STATUS, [
        r"payment", r"paid", r"success", r"refund", r"invoice",
        r"razorpay",
    ]),
    (QR_CODE, [
        r"qr\s*code", r"scan.*qr", r"where.*qr", r"get.*qr",
    ]),
    (RFID_HELP, [
        r"rfid", r"gate", r"rf\s?tag", r"tapping", r"tag",
    ]),
    (MY_BOOKING, [
        r"my booking", r"booking status", r"my slot", r"current booking",
        r"when.*park", r"how long.*park", r"active booking",
        r"booking detail", r"my reservation",
    ]),
    (BOOKING_HELP, [
        r"how to book", r"how do i book", r"book a slot", r"booking process",
        r"book parking", r"make a booking", r"steps to book",
        r"can'?t book", r"cannot book", r"can not book", r"why can'?t",
    ]),
    (VEHICLE_HELP, [
        r"vehicle", r"my car", r"register.*vehicle", r"add.*vehicle",
        r"license plate", r"number plate",
    ]),
    (IOT_STATUS, [
        r"iot", r"sensor", r"esp32", r"automated", r"gate control",
        r"hardware",
    ]),
    (GENERAL_PROJECT_HELP, [
        r"what is smartpark", r"about smartpark", r"how does.*work",
        r"help", r"features", r"what can you do", r"hi\b",
        r"hello", r"hey", r"\bwho are you\b",
    ]),
]

_DURATION_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:hrs?|hours?)"
    r"|\b(\d{1,2})\s*(am|pm)?\s*(?:to|-)\s*(\d{1,2})\s*(am|pm)?"
)


def detect_intent(message):
    """Classify a user message into an intent category."""
    text = message.lower()

    slot = parking_service.find_slot_in_message(message)
    if slot is not None:
        return SLOT_STATUS

    for intent, patterns in _INTENT_RULES:
        for pattern in patterns:
            if re.search(pattern, text):
                return intent

    return UNKNOWN


def extract_hours(message):
    """Best-effort extraction of a duration in hours from a message."""
    match = _DURATION_RE.search(message)
    if not match:
        return None

    if match.group(1) is not None:
        return float(match.group(1))

    if match.group(2) is not None and match.group(4) is not None:
        try:
            start = int(match.group(2))
            end = int(match.group(4))
            if (match.group(3) or "").lower() == "pm":
                start = start + 12 if start < 12 else start
            if (match.group(5) or "").lower() == "pm":
                end = end + 12 if end < 12 else end
            return float(end - start)
        except ValueError:
            return None

    return None


def build_data_context(intent, slot=None, hours=None, user=None, message=""):
    """Collect verified data from the DB for the given intent.

    Returns a plain dict ready to be embedded in the Gemini prompt.
    """
    context = {
        "intent": intent,
        "authenticated": bool(user and user.is_authenticated),
        "user_name": user.name if (user and user.is_authenticated) else None,
    }

    if intent in (AVAILABLE_SLOTS, RECOMMENDATION, IOT_STATUS):
        context["parking"] = {
            "available_slots": parking_service.get_available_slots(),
            "slot_counts": parking_service.get_slot_counts(),
            "data_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    elif intent == SLOT_STATUS:
        target = slot or parking_service.find_slot_in_message(message)
        context["slot"] = (
            parking_service.get_slot_status(
                target.slot_number if target else None
            )
        )

    elif intent == PRICE_QUERY:
        hours = hours or extract_hours(message)
        context["parking"] = {
            "hours_asked": hours,
            "price": parking_service.calculate_parking_price(hours)
            if hours is not None else None,
            "hourly_rate": parking_service.RATE_PER_HOUR,
            "minimum_fee": parking_service.MIN_PARKING_FEE,
        }

    if user and user.is_authenticated:
        if intent in (MY_BOOKING, PAYMENT_STATUS, QR_CODE):
            context["user_bookings"] = parking_service.get_user_bookings(
                user.id
            )
        if intent in (VEHICLE_HELP,):
            context["vehicles"] = parking_service.get_vehicles(user.id)

    return context


def get_project_facts():
    """Static, verified facts about the SmartPark AI system."""
    return {
        "system_name": "SmartPark AI - IoT Based Smart Vehicle Parking "
                       "Management System",
        "features": [
            "Online parking slot booking",
            "QR code entry/exit verification",
            "Online payment via Razorpay (UPI / cards / netbanking)",
            "RFID RC522 gate entry for registered vehicles",
            "ESP32 IoT sensors for slot monitoring",
            "AI-assisted parking guidance and analytics",
            "Vehicle registration and user dashboards",
        ],
        "parking_rule": (
            "Parking is charged at \u20b9100 per hour from the booking page, "
            "with a minimum charge of \u20b9100."
        ),
        "booking_steps": [
            "1. Login / create an account.",
            "2. Register your vehicle under My Vehicles.",
            "3. Open the Parking layout and choose an available slot.",
            "4. Select date, entry time and exit time.",
            "5. The parking fee is calculated automatically.",
            "6. Pay securely through Razorpay.",
            "7. On success a QR code is generated for the booking.",
            "8. Use the QR code (and/or registered RFID tag) at the gate.",
        ],
        "qr_flow": (
            "After a successful payment the booking is saved in the database "
            "and a QR code is generated under your booking receipt. "
            "Show the QR code at the entry gate for verification."
        ),
        "rfid_flow": (
            "Registered vehicles carry an RFID RC522 tag. When the tag is "
            "tapped at the gate, the IoT controller checks the database and "
            "can automatically open the gate and log entry/exit."
        ),
        "iot_flow": (
            "ESP32 controllers read parking-slot sensors and periodically "
            "update slot status in the database, which powers the dashboard, "
            "the parking layout page and this assistant."
        ),
        "entry_exit": (
            "Entry is verified at the gate using the booking QR code or "
            "RFID. Exit is processed from your My Bookings page, which "
            "frees the slot and finalises the parking fee."
        ),
    }


def build_system_instruction():
    facts = get_project_facts()

    facts_block = "\n".join(
        f"- {feature}" for feature in facts["features"]
    )

    instruction = f"""You are "SmartPark AI Assistant", the official AI assistant of the {facts['system_name']}.

Your job is to help users understand and use THIS SmartPark AI parking system. You are NOT a generic chatbot.

=== PROJECT FACTS (verified, about this system) ===
Features:
{facts_block}

Parking rule: {facts['parking_rule']}

Booking steps:
{facts['booking_steps']}

QR code flow:
{facts['qr_flow']}

RFID entry:
{facts['rfid_flow']}

IoT flow:
{facts['iot_flow']}

Entry/exit:
{facts['entry_exit']}

=== STRICT ACCURACY RULES ===
1. NEVER invent, guess or assume slot numbers, prices, booking status, payment status, user information, vehicle information or sensor status.
2. For any live parking question (availability, slot status, price, bookings, payments, vehicles, QR code status), ONLY use the LIVE PARKING DATA section of the query. The database is the source of truth.
3. If the data needed to answer is missing from the LIVE PARKING DATA section, and you cannot reasonably derive it from PROJECT FACTS, respond exactly: "I couldn't retrieve the latest parking information. Please try again or check the parking dashboard."
4. If the user asks about THEIR bookings/payment/vehicles but the LIVE PARKING DATA shows authenticated=false, ask them to log in first.
5. When recommending a slot, only recommend slots listed in available_slots. Never make up a slot.
6. Price calculations: use only the rate/price values given in LIVE PARKING DATA.
7. Do not claim a payment succeeded or an RFID authentication succeeded unless LIVE PARKING DATA confirms it.
8. Keep answers short, friendly and useful. Use a few emojis and short bullet lists where helpful. Show money as \u20b9.

You may use your general knowledge ONLY for the project features described above - never for live parking data.
"""

    return instruction.strip()


def build_gemini_query(intent, context, history, message):
    """Build the single prompt sent to Gemini with verified data embedded."""
    lines = [message.strip()]

    lines.append("")
    lines.append("=== LIVE PARKING DATA ===")
    if context.get("authenticated"):
        lines.append("authenticated: true")
        lines.append(f"user_name: {context.get('user_name')}")
    else:
        lines.append("authenticated: false")

    if context.get("parking"):
        lines.append(json.dumps(context["parking"], indent=2))

    if intent == SLOT_STATUS:
        if context.get("slot") is not None:
            lines.append("requested_slot:")
            lines.append(json.dumps(context["slot"], indent=2))
        else:
            lines.append(
                "requested_slot: NOT FOUND - the slot number the user asked "
                "about does not exist in the system."
            )

    if context.get("user_bookings"):
        lines.append("user_bookings:")
        lines.append(json.dumps(context["user_bookings"], indent=2))

    if context.get("vehicles"):
        lines.append("user_vehicles:")
        lines.append(json.dumps(context["vehicles"], indent=2))

    if intent == PRICE_QUERY and context.get("parking"):
        price = context["parking"].get("price")
        if price is None:
            lines.append(
                "price_for_requested_duration: NOT PROVIDED - no clear "
                "duration was given or the rate is unavailable."
            )
        else:
            lines.append(
                f"price_for_requested_duration: \u20b9{price['amount']} "
                f"for {price['hours']} hours"
            )

    hist = [h for h in history if isinstance(h, dict)] if history else []
    if hist:
        lines.append("")
        lines.append("=== CHAT HISTORY (previous turns) ===")
        for turn in hist[-6:]:
            role = "user" if turn.get("role") == "user" else "assistant"
            lines.append(f"{role}: {str(turn.get('text', ''))[:500]}")

    return "\n".join(lines)


class GeminiUnavailableError(Exception):
    """Raised when the Gemini API cannot be used."""


# --------------------------------------------------------------------------
# Offline answer engine
# Used when Gemini is unavailable (no key / quota / outage) so the
# assistant still answers from verified database data and project facts.
# --------------------------------------------------------------------------

_UNAVAILABLE_MSG = (
    "SmartPark AI Assistant is temporarily unavailable. You can still "
    "check your parking information from the dashboard."
)


def build_fallback_response(intent, context):
    """Deterministic, data-driven reply without Gemini."""
    facts = get_project_facts()
    parking = context.get("parking") or {}

    if not context.get("authenticated"):
        if intent in (MY_BOOKING, PAYMENT_STATUS, QR_CODE, VEHICLE_HELP):
            return (
                "Please log in first so I can check your account details. "
                "You can log in from the top-right of the website. 🔐"
            )

    if intent in (AVAILABLE_SLOTS, RECOMMENDATION):
        slots = parking.get("available_slots", [])
        counts = parking.get("slot_counts", {})
        if not slots:
            return (
                "Right now all parking slots are unavailable in the system. "
                "Please check the parking dashboard. 🅿️"
            )
        names = ", ".join(s["slot_number"] for s in slots)
        line = (
            f"🅿️ Currently **{len(slots)} of {counts.get('total', '?')}** "
            f"slots are available: **{names}**."
        )
        if intent == RECOMMENDATION:
            line += (
                "\n\nI recommend slot **" + slots[0]["slot_number"] +
                "** (Floor " + str(slots[0]["floor"]) +
                ", " + str(slots[0]["slot_type"]) + ")."
            )
        return line

    if intent == SLOT_STATUS:
        slot = context.get("slot")
        if slot is None:
            return (
                "That slot number does not exist in the SmartPark AI "
                "system. Check the parking dashboard for the real slots. 🅿️"
            )
        return (
            f"Slot **{slot['slot_number']}** (Floor {slot['floor']}, "
            f"{slot['slot_type']}) is currently **{slot['status']}**."
        )

    if intent == PRICE_QUERY:
        price = parking.get("price")
        if price is not None:
            hours = price["hours"]
            return (
                f"Parking for **{hours:g} hour"
                f"{'s' if hours != 1 else ''}** is approximately "
                f"**\u20b9{price['amount']}** "
                f"(\u20b9{price['rate_per_hour']}/hour, "
                f"minimum \u20b9{price['minimum_fee']})."
            )
        rate = parking.get("hourly_rate")
        minimum = parking.get("minimum_fee")

        if rate is not None:
            return (
                f"Parking costs **\u20b9{rate} per hour** with a "
                f"**minimum charge of \u20b9{minimum}**. The total is "
                "calculated from your entry and exit times when you book."
            )

        return (
            "I couldn't retrieve the current parking rate. "
            "Please check the booking page. 🤖"
        )

    if intent == MY_BOOKING:
        bookings = context.get("user_bookings") or []
        if not bookings:
            return "You have no bookings yet. You can book from the Parking layout page. 🚗"
        lines = ["Here are your recent bookings:"]
        for b in bookings[:3]:
            lines.append(
                f"• Booking #{b['id']} – Slot {b['slot_number']} on "
                f"{b['booking_date']} ({b['entry_time']} → {b['exit_time']}) – "
                f"{b['status']} / payment {b['payment_status'].lower()}, "
                f"\u20b9{float(b['parking_fee']):g}"
            )
        return "\n".join(lines)

    if intent == PAYMENT_STATUS:
        bookings = context.get("user_bookings") or []
        paid = [b for b in bookings if b.get("payment_status") == "Paid"]
        pending = [b for b in bookings if b.get("payment_status") != "Paid"]
        if not bookings:
            return "You have no payments recorded yet."
        lines = []
        if paid:
            lines.append(f"✅ **{len(paid)}** payment(s) confirmed: " +
                         ", ".join(f"booking #{b['id']}" for b in paid) + ".")
        if pending:
            lines.append("⏳ Pending/other: " +
                         ", ".join(
                             f"booking #{b['id']} ({b['payment_status']})"
                             for b in pending) + ".")
        if not lines:
            lines.append("No payment records found.")
        return " ".join(lines)

    if intent == QR_CODE:
        bookings = context.get("user_bookings") or []
        qr = next((b for b in bookings if b.get("qr_available")), None)
        if qr:
            return (
                f"Your QR code for booking #{qr['id']} is available. "
                f"Open **My Bookings** and view the receipt to scan it "
                f"at the entry gate. 📱\n{facts['qr_flow']}"
            )
        if bookings:
            return (
                "None of your bookings have a QR code yet. A QR code is "
                "generated only after a booking is created with a confirmed "
                "payment. 📱\n" + facts["qr_flow"]
            )
        return "You have no bookings, so no QR code exists yet. " + facts["qr_flow"]

    if intent == RFID_HELP:
        return facts["rfid_flow"]

    if intent == VEHICLE_HELP:
        vehicles = context.get("vehicles") or []
        if not vehicles:
            return (
                "You have no registered vehicles. Add one under **My "
                "Vehicles** before booking. 🚗"
            )
        lines = ["Your registered vehicles:"]
        for v in vehicles[:5]:
            tag = " (RFID registered)" if v.get("rfid_registered") else ""
            lines.append(
                f"• {v['vehicle_number']} – {v['vehicle_type']} "
                f"{v['brand']} {v['model']} {v['color']}{tag}"
            )
        return "\n".join(lines)

    if intent == IOT_STATUS:
        counts = parking.get("slot_counts", {})
        return (
            "The system uses ESP32 controllers with parking sensors that "
            "update slot status live in the database.\n"
            f"{facts['iot_flow']}\n"
            f"Current sensor snapshot → {counts.get('Available', 0)} "
            f"available, {counts.get('Reserved', 0)} reserved, "
            f"{counts.get('Occupied', 0)} occupied."
        )

    if intent == BOOKING_HELP:
        return (
            "Booking is easy! 🚗\n" +
            "\n".join(facts["booking_steps"]) +
            "\n\nAfter payment your slot is reserved and a QR code is "
            "generated for gate entry."
        )

    if intent == GENERAL_PROJECT_HELP:
        return (
            "I'm the **SmartPark AI Assistant** for the SmartPark AI "
            "parking system. 🙂\n\nFeatures:\n- " +
            "\n- ".join(facts["features"]) +
            "\n\nAsk me about available slots, prices, bookings, payments, "
            "QR codes, RFID entry or parking rules!"
        )

    if intent == UNKNOWN:
        return (
            "I can help with parking slots, prices, bookings, payments, "
            "QR codes, RFID entry, vehicles and the IoT system. "
            "Try asking: \"How many parking slots are available?\" or "
            "\"How much does parking cost?\""
        )

    return _UNAVAILABLE_MSG


def _generate_with_retry(client, model, query):
    """Call Gemini, retrying on transient 429/5xx quota spikes."""
    import time

    from google.genai import types

    config = types.GenerateContentConfig(
        system_instruction=build_system_instruction(),
        temperature=0.3,
        max_output_tokens=600,
    )

    delays = [1, 2]

    for attempt in range(len(delays) + 1):
        try:
            return client.models.generate_content(
                model=model,
                contents=query,
                config=config,
            )
        except Exception as exc:
            message = str(exc)
            retriable = (
                "429" in message or "503" in message
                or "RESOURCE_EXHAUSTED" in message
            )
            if not retriable or attempt >= len(delays):
                raise
            time.sleep(delays[attempt])

    raise GeminiUnavailableError("Gemini request failed after retries.")


def _context_aware_intent(intent, message, history):
    """Use chat history to refine a vague follow-up question.

    e.g. "How much for 4 hours?" then "What about 6 hours?" should be
    understood as another price question.
    """
    if intent != UNKNOWN:
        return intent

    hist_text = " ".join(
        str(turn.get("text", ""))
        for turn in (history or [])
        if isinstance(turn, dict)
    )

    if any(
        re.search(pattern, message + " " + hist_text)
        for pattern in _PRICE_PATTERNS
    ):
        return PRICE_QUERY

    return intent


def generate_response(message, history, user, intent=None, context=None):
    """Full chatbot pipeline entry point.

    Returns (intent, response_text).
    """
    from config import Config

    if intent is None:
        intent = detect_intent(message)
    intent = _context_aware_intent(intent, message, history)
    slot = parking_service.find_slot_in_message(message)
    hours = extract_hours(message)

    if context is None:
        context = build_data_context(
            intent=intent,
            slot=slot,
            hours=hours,
            user=user,
            message=message,
        )

    if not getattr(Config, "GEMINI_ENABLED", False):
        raise GeminiUnavailableError("Gemini API key is not configured.")

    try:
        from google import genai
        from google.genai import types

        timeout_ms = int(
            getattr(Config, "GEMINI_TIMEOUT_MS", 8000)
        )

        client = genai.Client(
            api_key=Config.GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )

        query = build_gemini_query(intent, context, history, message)

        response = _generate_with_retry(client, Config.GEMINI_MODEL, query)

        if not response or not response.text:
            raise GeminiUnavailableError("Gemini returned an empty response.")

        return intent, response.text.strip()

    except GeminiUnavailableError as exc:
        raise exc

    except ImportError as exc:
        raise GeminiUnavailableError(
            "google-genai is not installed."
        ) from exc

    except Exception as exc:
        raise GeminiUnavailableError(str(exc)) from exc