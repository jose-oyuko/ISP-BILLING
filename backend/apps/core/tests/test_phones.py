import pytest

from apps.core.phones import InvalidPhoneNumber, format_phone, mask_phone, normalize_phone


@pytest.mark.parametrize(
    "raw",
    [
        "0712345678",
        "0712 345 678",
        "0712-345-678",
        "+254712345678",
        "+254 712 345 678",
        "254712345678",
        "712345678",
        "(0712) 345678",
    ],
)
def test_normalize_safaricom_style_numbers(raw):
    assert normalize_phone(raw) == "254712345678"


@pytest.mark.parametrize(
    ("raw", "expected"), [("0110123456", "254110123456"), ("0100 123 456", "254100123456")]
)
def test_normalize_01_prefix_numbers(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "07123", "07123456789", "0201234567", "+255712345678", "abc", "0812345678", None],
)
def test_invalid_numbers_are_rejected(raw):
    with pytest.raises(InvalidPhoneNumber):
        normalize_phone(raw)


def test_invalid_number_error_is_user_friendly():
    with pytest.raises(InvalidPhoneNumber) as info:
        normalize_phone("123")
    assert info.value.code == "invalid_phone"
    assert "0712 345 678" in info.value.message


def test_format_for_display():
    assert format_phone("254712345678") == "0712 345 678"


def test_mask_for_logs():
    assert mask_phone("254712345678") == "2547****678"


def test_surrounding_whitespace_is_stripped_not_stored():
    assert normalize_phone(" 0712345678\n") == "254712345678"


@pytest.mark.parametrize("raw", ["٠٧١٢٣٤٥٦٧٨", "٧١٢٣٤٥٦٧٨", "0712345678x"])
def test_non_ascii_digits_and_junk_are_rejected(raw):
    with pytest.raises(InvalidPhoneNumber):
        normalize_phone(raw)
