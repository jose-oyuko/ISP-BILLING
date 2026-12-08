"""Money helpers. All amounts are stored as integer cents of KES (decision D-030)."""

from decimal import Decimal, InvalidOperation

# A trillion shillings is far above any real payment, and well within exact Decimal precision.
MAX_DIGITS_BEFORE_POINT = 13


def to_cents(amount: Decimal | int | str) -> int:
    """Convert shillings to cents: "1250.50" -> 125050, 20 -> 2000.

    Floats are refused on purpose: 0.1 + 0.2 != 0.3 in floating point.
    """
    if isinstance(amount, bool | float):
        raise TypeError("Use Decimal, int or str for money, never float or bool.")
    try:
        value = Decimal(str(amount).strip())
    except InvalidOperation as exc:
        raise ValueError(f"Not a valid amount: {amount!r}") from exc
    if not value.is_finite():
        raise ValueError(f"Not a valid amount: {amount!r}")
    if value.adjusted() > MAX_DIGITS_BEFORE_POINT - 1:
        raise ValueError(f"Amount is too large: {amount!r}")
    exponent = value.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValueError(f"Amounts have at most 2 decimal places: {amount!r}")
    return int(value * 100)


def format_kes(cents: int) -> str:
    """Display cents as shillings: 125000 -> "KES 1,250", 125050 -> "KES 1,250.50"."""
    if isinstance(cents, bool) or not isinstance(cents, int):
        raise TypeError("Amounts in cents must be int.")
    sign = "-" if cents < 0 else ""
    shillings, remainder = divmod(abs(cents), 100)
    text = f"{shillings:,}" + (f".{remainder:02d}" if remainder else "")
    return f"{sign}KES {text}"
