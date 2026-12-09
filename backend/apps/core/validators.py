import unicodedata

from django.core.exceptions import ValidationError


def validate_plain_text(value: str) -> None:
    """One line of ordinary text: no control characters (newlines, tabs) and no invisible
    formatting characters (e.g. right-to-left overrides). Names shown in page titles and
    email subjects must be plain, or they can break headers or disguise text."""
    if any(unicodedata.category(char) in {"Cc", "Cf"} for char in value):
        raise ValidationError(
            "Use plain text on one line, without special characters.", code="plain_text"
        )
