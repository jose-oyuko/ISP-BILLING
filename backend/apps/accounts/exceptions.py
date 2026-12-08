from apps.core.exceptions import DomainError


class InvalidCredentials(DomainError):
    code = "invalid_credentials"
    message = "Email or password is incorrect."


class AccountLocked(DomainError):
    code = "account_locked"
    status_code = 429
    message = "Too many failed attempts. Try again in 15 minutes, or reset your password."


class NoAccess(DomainError):
    code = "no_access"
    status_code = 403
    message = "Your account doesn't have access to any active ISP. Contact your administrator."


class TenantNotAvailable(DomainError):
    code = "tenant_not_available"
    status_code = 403
    message = "You don't have access to that ISP."


class InvalidResetLink(DomainError):
    code = "invalid_reset_link"
    message = "This password reset link is invalid or has expired. Request a new one."
