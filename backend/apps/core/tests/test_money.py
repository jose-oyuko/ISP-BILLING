from decimal import Decimal

import pytest

from apps.core.money import format_kes, to_cents


@pytest.mark.parametrize(
    ("amount", "cents"),
    [
        (20, 2000),
        ("1250.50", 125050),
        ("1250.5", 125050),
        (Decimal("0.01"), 1),
        (" 99 ", 9900),
        ("0", 0),
        ("-50", -5000),
        ("1E+3", 100000),
    ],
)
def test_to_cents(amount, cents):
    assert to_cents(amount) == cents


@pytest.mark.parametrize("amount", [20.5, 0.1, True])
def test_to_cents_refuses_float_and_bool(amount):
    with pytest.raises(TypeError):
        to_cents(amount)


@pytest.mark.parametrize("amount", ["abc", "", "1.234", "NaN", "Infinity", "12,000"])
def test_to_cents_refuses_invalid_amounts(amount):
    with pytest.raises(ValueError):
        to_cents(amount)


@pytest.mark.parametrize(
    ("cents", "text"),
    [
        (2000, "KES 20"),
        (125000, "KES 1,250"),
        (125050, "KES 1,250.50"),
        (5, "KES 0.05"),
        (0, "KES 0"),
        (-150000, "-KES 1,500"),
        (100000000, "KES 1,000,000"),
    ],
)
def test_format_kes(cents, text):
    assert format_kes(cents) == text


@pytest.mark.parametrize("value", [20.0, "2000", True, Decimal("20")])
def test_format_kes_requires_int(value):
    with pytest.raises(TypeError):
        format_kes(value)


def test_to_cents_refuses_absurdly_large_amounts():
    with pytest.raises(ValueError):
        to_cents("1" + "0" * 27)
