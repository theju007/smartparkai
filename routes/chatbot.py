"""SmartPark AI Assistant API endpoint.

POST /api/chatbot
Body (JSON): { "message": str, "history": [{role, text}, ...] }
Response:    { "success": true, "response": str, "intent": str }
"""

import time
from collections import defaultdict, deque

from flask import (
    Blueprint,
    jsonify,
    request,
    current_app,
)

from flask_login import current_user

from services import chatbot_service
from services.chatbot_service import (
    generate_response,
    GeminiUnavailableError,
    build_fallback_response,
    build_data_context,
    detect_intent,
)

chatbot_bp = Blueprint(
    "chatbot",
    __name__,
    url_prefix="/api",
)

# Simple in-memory rate limiter: { ip: deque of request timestamps }
_request_log = defaultdict(deque)

MAX_MESSAGE_LENGTH = 1000
MAX_HISTORY_TURNS = 6


def _rate_allowed(ip):
    limit = current_app.config.get("CHATBOT_RATE_LIMIT", 20)
    now = time.time()
    log = _request_log[ip]

    while log and now - log[0] > 60:
        log.popleft()

    if len(log) >= limit:
        return False

    log.append(now)
    return True


@chatbot_bp.route("/chatbot", methods=["POST"])
def chatbot():
    data = request.get_json(silent=True)

    if not data or not isinstance(data, dict):
        return jsonify(
            success=False,
            response="Invalid request. Please send a message.",
        ), 400

    message = str(data.get("message", "")).strip()

    if not message:
        return jsonify(
            success=False,
            response="Please type a message first.",
        ), 400

    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify(
            success=False,
            response="Your message is too long. Please keep it under "
                     f"{MAX_MESSAGE_LENGTH} characters.",
        ), 400

    ip = request.remote_addr or "unknown"

    if not _rate_allowed(ip):
        return jsonify(
            success=False,
            response="You are sending messages too quickly. Please wait a "
                     "moment and try again.",
        ), 429

    history = data.get("history") or []

    try:
        filtered_history = []
        for turn in history[-MAX_HISTORY_TURNS:]:
            if not isinstance(turn, dict):
                continue
            role = turn.get("role")
            text = str(turn.get("text", ""))[:MAX_MESSAGE_LENGTH]
            if role in ("user", "assistant") and text:
                filtered_history.append({"role": role, "text": text})
        filtered_history = filtered_history[-MAX_HISTORY_TURNS:]
    except Exception:
        filtered_history = []

    # Work with the Logged-In user when available (anonymous otherwise).
    user = current_user if current_user.is_authenticated else None

    intent = detect_intent(message)
    intent = chatbot_service._context_aware_intent(intent, message, filtered_history)
    context = build_data_context(
        intent=intent,
        slot=chatbot_service.parking_service.find_slot_in_message(message),
        hours=chatbot_service.extract_hours(message),
        user=current_user if current_user.is_authenticated else None,
        message=message,
    )

    try:
        intent, response_text = generate_response(
            message,
            filtered_history,
            user,
            intent=intent,
            context=context,
        )
        return jsonify(
            success=True,
            response=response_text,
            intent=intent,
        )

    except GeminiUnavailableError as exc:
        current_app.logger.warning("Chatbot fallback: %s", exc)
        return jsonify(
            success=True,
            response=build_fallback_response(intent, context),
            intent=intent,
        )

    except Exception:
        current_app.logger.exception("Chatbot request failed")
        return jsonify(
            success=True,
            response=(
                "Unable to retrieve the latest parking information. "
                "Please try again."
            ),
            intent="ERROR",
        )