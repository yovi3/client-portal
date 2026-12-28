import logging
import re
from dataclasses import dataclass
from typing import Optional

from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client

from ..config import get_settings


logger = logging.getLogger(__name__)
settings = get_settings()

_has_sender = bool(settings.twilio_messaging_service_sid or settings.twilio_phone_number)
if not all([settings.twilio_account_sid, settings.twilio_auth_token, _has_sender]):
    logger.warning("Twilio configuration missing. SMS runs in simulation mode (logged, not sent).")
    _twilio_client = None
else:
    _twilio_client = Client(settings.twilio_account_sid, settings.twilio_auth_token)

# Twilio error 21610: the recipient has replied STOP to this sender.
TWILIO_ERROR_UNSUBSCRIBED = 21610

DEFAULT_ERROR_TEXT = "Couldn't send right now. Try again or let an admin know."

# Plain-language reasons staff see when a text fails. Raw Twilio errors stay in server logs.
_ERROR_TEXT = {
    20003: "Texting service isn't available right now. Please let an admin know.",
    20005: "Texting service isn't active right now. Please let an admin know.",
    21211: "The phone number isn't valid.",
    21408: "Texting to this country isn't enabled.",
    21606: "Texting isn't set up properly right now. Please let an admin know.",
    21608: "This texting account is in trial mode and can't text this number.",
    21610: "The client has opted out of texts (replied STOP).",
    21612: "This number can't be texted right now.",
    21614: "This number can't receive texts (probably a landline).",
    21617: "The text was too long to send.",
    30003: "The phone is off or unreachable.",
    30004: "The client's carrier blocked the text.",
    30005: "The number doesn't exist or is no longer in service.",
    30006: "This number can't receive texts (landline or unreachable carrier).",
    30007: "The carrier filtered the text as possible spam.",
    30008: "The carrier couldn't deliver the text.",
    30034: "Texts are blocked until the firm's texting registration is approved.",
}

_RAW_ERROR_RE = re.compile(
    r"unable to create record|authentication failed|https?://|"
    r"\b(?:AC|SM|MG|PN)[0-9a-f]{32}\b|\btwilio\b|with status \d+|"
    r"\bhttp\s+\d{3}\b|traceback|exception",
    re.IGNORECASE,
)
_AUTH_ERROR_RE = re.compile(r"authentication failed|not active", re.IGNORECASE)
_CODE_RE = re.compile(r"\b(\d{5})\b")


def describe_error(code) -> str:
    try:
        code = int(code)
    except (TypeError, ValueError):
        return DEFAULT_ERROR_TEXT
    return _ERROR_TEXT.get(code, DEFAULT_ERROR_TEXT)


def sanitize_error_text(error: Optional[str]) -> Optional[str]:
    """Never expose raw Twilio SDK logs, account SIDs, or URLs to staff."""
    text = (error or "").strip()
    if not text:
        return None
    if not _RAW_ERROR_RE.search(text):
        return text
    if _AUTH_ERROR_RE.search(text):
        return _ERROR_TEXT[20003]
    for match in _CODE_RE.finditer(text):
        known = _ERROR_TEXT.get(int(match.group(1)))
        if known:
            return known
    return DEFAULT_ERROR_TEXT


@dataclass
class SendResult:
    status: str                  # "sent", "failed" or "simulated"
    sid: Optional[str] = None
    error_code: Optional[int] = None
    error_text: Optional[str] = None


def build_client_text(sender_first_name: Optional[str], content: str) -> str:
    """Text a client receives for a portal message.

    Starts with the firm's name (carriers require the sender to be identified) and
    the staff member's first name. Deliberately leaves out the case title, which can
    hold sensitive details and shows on lock screens.
    """
    who = f" - {sender_first_name}" if sender_first_name else ""
    return f"{settings.sms_sender_name}{who}: {content.strip()}"


def status_callback_url() -> Optional[str]:
    """Where Twilio reports delivery updates. Only a public https backend can receive them."""
    base = (settings.backend_base_url or "").rstrip("/")
    return f"{base}/api/twilio/webhook/status" if base.startswith("https://") else None


def _masked(number: str) -> str:
    """Logs show only the last 4 digits of a phone number, and never the message itself:
    the database keeps the full record; the log only needs enough to troubleshoot."""
    digits = "".join(ch for ch in (number or "") if ch.isdigit())
    return f"...{digits[-4:]}" if digits else "(no number)"


def send_sms(to_number: str, body: str) -> SendResult:
    """Send one text.

    Blocking network call: callers in async code must run it off the event loop
    (asyncio.to_thread) so live chat is not held up while Twilio responds.
    """
    if not _twilio_client:
        logger.info("SMS SIMULATION to %s (%d characters)", _masked(to_number), len(body or ""))
        return SendResult(status="simulated")
    params = {"body": body, "to": to_number}
    if settings.twilio_messaging_service_sid:
        params["messaging_service_sid"] = settings.twilio_messaging_service_sid
    else:
        params["from_"] = settings.twilio_phone_number
    callback = status_callback_url()
    if callback:
        params["status_callback"] = callback
    try:
        message = _twilio_client.messages.create(**params)
        logger.info("SMS sent (SID: %s) to %s", message.sid, _masked(to_number))
        return SendResult(status="sent", sid=message.sid)
    except TwilioRestException as e:
        logger.error("Twilio refused SMS to %s: %s %s", _masked(to_number), e.code, e.msg)
        return SendResult(status="failed", error_code=e.code, error_text=describe_error(e.code))
    except Exception as e:
        logger.error("Failed to send SMS to %s: %s", _masked(to_number), str(e))
        return SendResult(status="failed", error_text="Couldn't send right now. Try again in a minute.")
