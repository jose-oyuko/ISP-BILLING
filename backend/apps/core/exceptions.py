class NoTenantSelected(RuntimeError):
    """Tenant-owned data was accessed with no tenant selected.

    This is a programming error: wrap the code in `tenant_context(...)`, or, for genuine
    platform-level work only, in `unscoped()`.
    """


class CrossTenantWrite(RuntimeError):
    """Code tried to save a row belonging to a different tenant than the current one."""


class DomainError(Exception):
    """A business rule was broken. The API turns it into a 4xx response with a clear message.

    Subclass it per case, e.g.:

        class PaymentAlreadyApplied(DomainError):
            code = "payment_already_applied"
            status_code = 409
            message = "This payment has already been applied."
    """

    code = "invalid"
    status_code = 400
    message = "The request could not be completed."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        fields: dict[str, list[str]] | None = None,
    ) -> None:
        if message is not None:
            self.message = message
        if code is not None:
            self.code = code
        self.fields = fields or {}
        super().__init__(self.message)
