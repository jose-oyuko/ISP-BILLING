"""Kenyan mobile numbers (decision D-043).

Stored as 12 digits with the country code and no plus: 254712345678.
Shown to people as 0712 345 678. Masked in logs as 2547****678.
"""

import re

from apps.core.exceptions import DomainError

# Kenyan mobile numbers: 9 digits after the country code, starting with 7 or 1
# (e.g. 0712..., 0110...). Landlines are not accepted: customers pay by mobile money.
_LOCAL_MOBILE = re.compile(r"[17][0-9]{8}")  # ASCII digits only; used with fullmatch
_SEPARATORS = re.compile(r"[\s\-().]")


class InvalidPhoneNumber(DomainError):
    code = "invalid_phone"
    message = "Enter a valid Kenyan mobile number, like 0712 345 678."


def normalize_phone(raw: str) -> str:
    """Accepts 0712 345 678, +254712345678, 254712345678, 712345678 -> 254712345678."""
    digits = _SEPARATORS.sub("", raw or "")
    if digits.startswith("+"):
        digits = digits[1:]
    if digits.startswith("254"):
        local = digits[3:]
    elif digits.startswith("0"):
        local = digits[1:]
    else:
        local = digits
    if not _LOCAL_MOBILE.fullmatch(local):
        raise InvalidPhoneNumber()
    return "254" + local


def format_phone(stored: str) -> str:
    """254712345678 -> 0712 345 678"""
    local = "0" + stored[3:]
    return f"{local[:4]} {local[4:7]} {local[7:]}"


def mask_phone(stored: str) -> str:
    """254712345678 -> 2547****678 (for logs: enough to correlate, not enough to identify)."""
    return f"{stored[:4]}****{stored[-3:]}"
