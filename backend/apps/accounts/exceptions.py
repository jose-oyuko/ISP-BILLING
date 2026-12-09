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


class InvalidTwoFactorCode(DomainError):
    code = "invalid_two_factor_code"
    message = "That code isn't right. Check your authenticator app and try again."


class TwoFactorAlreadyEnabled(DomainError):
    code = "two_factor_already_enabled"
    status_code = 409
    message = "Two-factor login is already on."


class TwoFactorLoginExpired(DomainError):
    code = "two_factor_expired"
    message = "That took too long. Log in again."


class InvitationNotValid(DomainError):
    code = "invitation_not_valid"
    message = "This invitation has expired, was cancelled or was already used."


class NotAllowed(DomainError):
    code = "not_allowed"
    status_code = 403
    message = "You can't do that."


class MemberNotFound(DomainError):
    code = "not_found"
    status_code = 404
    message = "No such team member."
