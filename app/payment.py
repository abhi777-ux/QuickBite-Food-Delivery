"""Simulated payment gateway for FR5 (UPI, card, cash on delivery).

No real money moves. The gateway validates the details the way a real one
would and approves or declines the payment. Two test values always decline,
so the failure path can be demonstrated:

* UPI ID ``fail@upi``
* Card number ``4000 0000 0000 0002``

Full card numbers and CVVs are never stored; only the last four digits are kept.
"""
import re
import secrets
from dataclasses import dataclass
from datetime import date

UPI_RE = re.compile(r"^[a-zA-Z0-9.\-_]{2,64}@[a-zA-Z]{2,32}$")
DECLINED_UPI = "fail@upi"
DECLINED_CARD = "4000000000000002"


class PaymentError(Exception):
    """Raised when details are invalid or the payment is declined."""


@dataclass
class PaymentResult:
    status: str        # SUCCESS for UPI/card, PENDING for COD
    txn_ref: str | None
    detail: str


def luhn_ok(number: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _check_expiry(expiry: str, today: date | None = None) -> None:
    m = re.fullmatch(r"(\d{2})/(\d{2})", expiry or "")
    if not m:
        raise PaymentError("Card expiry must be in MM/YY format")
    month, year = int(m.group(1)), 2000 + int(m.group(2))
    if not 1 <= month <= 12:
        raise PaymentError("Card expiry month is invalid")
    today = today or date.today()
    if (year, month) < (today.year, today.month):
        raise PaymentError("Card has expired")


def process_payment(method: str, amount: float, *, upi_id=None, card_number=None,
                    card_expiry=None, card_cvv=None, card_name=None) -> PaymentResult:
    if amount <= 0:
        raise PaymentError("Amount must be positive")

    if method == "COD":
        return PaymentResult("PENDING", None, "Cash on delivery")

    if method == "UPI":
        upi = (upi_id or "").strip()
        if not UPI_RE.match(upi):
            raise PaymentError("Enter a valid UPI ID, e.g. name@okbank")
        if upi.lower() == DECLINED_UPI:
            raise PaymentError("Payment declined by UPI app. Your cart is unchanged.")
        return PaymentResult("SUCCESS", "UPI" + secrets.token_hex(5).upper(), f"UPI {upi}")

    if method == "CARD":
        number = re.sub(r"[\s-]", "", card_number or "")
        if not re.fullmatch(r"\d{16}", number) or not luhn_ok(number):
            raise PaymentError("Enter a valid 16-digit card number")
        _check_expiry(card_expiry)
        if not re.fullmatch(r"\d{3}", card_cvv or ""):
            raise PaymentError("CVV must be 3 digits")
        if not (card_name or "").strip():
            raise PaymentError("Name on card is required")
        if number == DECLINED_CARD:
            raise PaymentError("Card declined by bank. Your cart is unchanged.")
        return PaymentResult("SUCCESS", "CRD" + secrets.token_hex(5).upper(),
                             f"Card ending {number[-4:]}")

    raise PaymentError("Unsupported payment method")
