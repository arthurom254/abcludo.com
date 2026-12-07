import json
import os
import re
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from openai import OpenAI

MODEL = "openai/gpt-oss-20b"
NAIROBI = ZoneInfo("Africa/Nairobi")

SCHEMA = {
    "type": "object",
    "properties": {
        "transaction_id": {"type": "string"},
        "amount": {"type": "number"},
        "balance": {"type": "number"},
        "name": {"type": "string"},
        "phone_number": {"type": "string"},
    },
    "required": ["transaction_id", "amount", "balance", "name", "phone_number"],
    "additionalProperties": False,
}

INSTRUCTIONS = """You extract data from M-PESA SMS messages.
Return ONLY JSON with these fields:
- transaction_id: the code at the very start of the message (e.g. UL3K04UYJP)
- amount: the amount of the transaction as a number (no 'Ksh', no commas)
- balance: the 'New M-PESA balance' as a number (no 'Ksh', no commas)
- name: the other party's name, with single spaces, exactly as written
- phone_number: the other party's phone number exactly as shown in the message
  (it may be masked, e.g. 0713***095; never guess the hidden digits)
Do not invent values. Ignore promotional text and links."""


class NotAReceiptError(ValueError):
    """Message is not an M-PESA 'received' transaction."""


class ValidationError(ValueError):
    """Parsed data failed validation."""


RECEIVED_RE = re.compile(
    r"^\s*[A-Z0-9]{10}\s+Confirmed\.?\s*You have received\s+Ksh", re.I
)
KSH = r"Ksh\s?([\d,]+(?:\.\d{1,2})?)"
NORMAL_RE = re.compile(
    r"^(?P<txn>[A-Z0-9]{10}) Confirmed\.?\s*You have received "
    r"Ksh\s?(?P<amount>[\d,]+(?:\.\d{1,2})?) "
    r"from (?P<name>.+?) (?P<phone>(?:\+?254|0)[\d*]{6,12})\b"
    r".*?balance is Ksh\s?(?P<balance>[\d,]+(?:\.\d{1,2})?)",
    re.I,
)
DATE_RE = re.compile(
    r"on (\d{1,2})/(\d{1,2})/(\d{2,4}) at (\d{1,2}):(\d{2})\s?(AM|PM)", re.I
)


def _dec(s: str) -> Decimal:
    return Decimal(s.replace(",", ""))


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# --------------------------------------------------------------------------- #
# Parsers
# --------------------------------------------------------------------------- #
def parse_normal(message: str) -> dict | None:
    """Deterministic regex parser. Returns None when the format doesn't match."""
    m = NORMAL_RE.match(_squash(message))
    if not m:
        return None
    return {
        "transaction_id": m["txn"],
        "amount": _dec(m["amount"]),
        "balance": _dec(m["balance"]),
        "name": m["name"],
        "phone_number": m["phone"],
    }


def parse_with_llm(message: str) -> dict:
    client = OpenAI(
        api_key=os.environ["GROQ_API_KEY"],
        base_url="https://api.groq.com/openai/v1",
    )
    response = client.responses.create(
        model=MODEL,
        instructions=INSTRUCTIONS,
        input=message,
        temperature=0,
        text={
            "format": {
                "type": "json_schema",
                "name": "mpesa_message",
                "schema": SCHEMA,
                "strict": True,
            }
        },
    )
    data = json.loads(response.output_text)
    data["amount"] = Decimal(str(data["amount"]))
    data["balance"] = Decimal(str(data["balance"]))
    data["name"] = _squash(data["name"])
    return data


def extract_datetime(message: str) -> datetime | None:
    m = DATE_RE.search(message)
    if not m:
        return None
    day, month, year, hour, minute, ampm = m.groups()
    year = int(year)
    year += 2000 if year < 100 else 0
    hour = int(hour) % 12 + (12 if ampm.upper() == "PM" else 0)
    try:
        return datetime(year, int(month), int(day), hour, int(minute), tzinfo=NAIROBI)
    except ValueError:
        return None


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def validate(data: dict, message: str) -> None:
    missing = [k for k in SCHEMA["required"] if data.get(k) in (None, "")]
    if missing:
        raise ValidationError(f"Missing fields: {missing}")
    if not re.fullmatch(r"[A-Z0-9]{10}", data["transaction_id"]):
        raise ValidationError(f"Bad transaction id: {data['transaction_id']!r}")
    if data["amount"] <= 0:
        raise ValidationError(f"Amount must be positive: {data['amount']}")
    if data["balance"] < data["amount"]:
        raise ValidationError(
            f"Balance ({data['balance']}) is less than amount ({data['amount']})"
        )

    text = _squash(message)
    for field in ("transaction_id", "name", "phone_number"):
        if data[field] not in text:
            raise ValidationError(f"{field} not found in message")

    all_amounts = [_dec(x) for x in re.findall(KSH, text, re.I)]
    for field in ("amount", "balance"):
        if data[field] not in all_amounts:
            raise ValidationError(f"{field} {data[field]} does not appear in message")

    amt = re.search(r"received\s+" + KSH, text, re.I)
    bal = re.search(r"balance is\s+" + KSH, text, re.I)
    if not amt or not bal:
        raise ValidationError("Could not locate labelled amount/balance in message")
    if data["amount"] != _dec(amt.group(1)):
        raise ValidationError(f"amount != figure after 'received' ({amt.group(1)})")
    if data["balance"] != _dec(bal.group(1)):
        raise ValidationError(f"balance != figure after 'balance is' ({bal.group(1)})")


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def parse_mpesa(message: str) -> tuple[dict, bool]:
    """Return (data, is_grok). Raises NotAReceiptError / ValidationError.

    The normal parser runs first. The LLM is only called when it fails to
    match or its output fails validation; is_grok is then True.
    """
    if not RECEIVED_RE.search(message):
        raise NotAReceiptError("Not a 'You have received' M-PESA message")

    data = parse_normal(message)
    if data is not None:
        try:
            validate(data, message)
            data["transaction_at"] = extract_datetime(message)
            return data, False
        except ValidationError:
            pass  # fall through to the LLM

    data = parse_with_llm(message)
    validate(data, message)
    data["transaction_at"] = extract_datetime(message)
    return data, True