"""Login, ISP selection, password reset and tenant bootstrap.

Membership lookups here use `unscoped()`: working out WHICH tenant a user belongs to has to
happen before any tenant is selected. That is the justified platform-level use of unscoped().
"""

import logging
import time
from dataclasses import dataclass
from uuid import UUID

from django.contrib.auth import authenticate, login, password_validation
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode

from apps.accounts import events, lockout, two_factor
from apps.accounts.exceptions import (
    AccountLocked,
    InvalidCredentials,
    InvalidResetLink,
    InvalidTwoFactorCode,
    NoAccess,
    TenantNotAvailable,
    TwoFactorLoginExpired,
)
from apps.accounts.models import Membership, User
from apps.accounts.roles import Role, capabilities_for
from apps.accounts.tasks import send_password_reset_email
from apps.core.exceptions import DomainError
from apps.core.tenancy import tenant_context, unscoped
from apps.tenants import services as tenants
from apps.tenants.models import Tenant

logger = logging.getLogger(__name__)

SESSION_TENANT_KEY = "active_tenant_id"
# Password checked, waiting for the two-factor code: {"user_id": ..., "at": unix time}.
SESSION_PENDING_KEY = "pending_two_factor"
PENDING_SECONDS = 5 * 60
# When this session passed the code step: the time 2FA was switched on, as it was then
# (two_factor.enabled_since). TenantMiddleware ends sessions where it doesn't match.
SESSION_TWO_FACTOR_KEY = "two_factor_verified"


# --- Memberships --------------------------------------------------------------------------


def active_memberships_for(user: User) -> list[Membership]:
    """Memberships the user can work in: active membership, ISP not suspended."""
    with unscoped():
        return list(
            Membership.objects.select_related("tenant")
            .filter(user=user, is_active=True)
            .exclude(tenant__status=Tenant.Status.SUSPENDED)
            .order_by("tenant__name")
        )


def find_user(email: str) -> User | None:
    return User.objects.filter(email=email.strip().lower()).first()


def get_active_membership(user: User, tenant_id: UUID | str) -> Membership | None:
    try:
        tenant_uuid = UUID(str(tenant_id))
    except ValueError:
        return None
    with unscoped():
        return (
            Membership.objects.select_related("tenant", "user")
            .filter(user=user, tenant_id=tenant_uuid, is_active=True)
            .exclude(tenant__status=Tenant.Status.SUSPENDED)
            .first()
        )


# --- Login --------------------------------------------------------------------------------


@dataclass
class SessionInfo:
    user: User
    membership: Membership | None
    memberships: list[Membership]

    def as_dict(self) -> dict:
        membership = self.membership
        return {
            "user": {
                "id": str(self.user.id),
                "email": self.user.email,
                "full_name": self.user.full_name,
                "is_platform_staff": self.user.is_staff,
            },
            "tenant": (
                {
                    "id": str(membership.tenant.id),
                    "name": membership.tenant.name,
                    "slug": membership.tenant.slug,
                    "status": membership.tenant.status,
                }
                if membership
                else None
            ),
            "role": membership.role if membership else None,
            "permissions": capabilities_for(membership.role) if membership else [],
            "two_factor": {
                "enabled": two_factor.is_enabled(self.user),
                "required": two_factor.is_required(self.user, membership),
            },
            "memberships": [
                {"tenant_id": str(m.tenant.id), "tenant_name": m.tenant.name, "role": m.role}
                for m in self.memberships
            ],
        }


@dataclass
class LoginResult:
    """next_step is "done" (logged in: see session) or "two_factor" (send the app's code)."""

    next_step: str
    session: SessionInfo | None = None

    def as_dict(self) -> dict:
        return {
            "next_step": self.next_step,
            "session": self.session.as_dict() if self.session else None,
        }


def log_in(request: HttpRequest, email: str, password: str) -> LoginResult:
    """Check the password. People with two-factor login on must then send a code
    (verify_login_code); everyone else is logged in straight away.

    The ISP is selected automatically when the user works for exactly one; otherwise the
    client must call select_tenant().
    """
    # Lockout and attempt counting happen inside authenticate() (accounts/backends.py).
    user = authenticate(request, username=email, password=password)
    if user is None:
        if getattr(request, "login_locked", False):
            raise AccountLocked()
        raise InvalidCredentials()

    memberships = active_memberships_for(user)
    if not memberships and not user.is_staff:
        events.login_refused.send(sender=User, user=user, reason="no_access")
        raise NoAccess()

    if two_factor.is_enabled(user):
        request.session.cycle_key()
        request.session.pop(SESSION_TENANT_KEY, None)
        request.session[SESSION_PENDING_KEY] = {"user_id": str(user.pk), "at": time.time()}
        return LoginResult(next_step="two_factor")
    return LoginResult(next_step="done", session=_complete_login(request, user, memberships))


def verify_login_code(request: HttpRequest, code: str, ip: str) -> LoginResult:
    """Second step of login: the code from the authenticator app, or a backup code."""
    pending = request.session.get(SESSION_PENDING_KEY) or {}
    user = None
    if time.time() - pending.get("at", 0) <= PENDING_SECONDS:
        user = User.objects.filter(pk=pending.get("user_id"), is_active=True).first()
    if user is None:
        request.session.pop(SESSION_PENDING_KEY, None)
        raise TwoFactorLoginExpired()

    # Same brute-force limits as passwords, on their own counters.
    lockout_key = f"2fa:{user.email}"
    if not lockout.register_attempt(lockout_key, ip):
        events.two_factor_failed.send(sender=User, user=user, reason="locked")
        raise AccountLocked()
    method = two_factor.verify(user, code)
    if method is None:
        events.two_factor_failed.send(sender=User, user=user, reason="invalid_two_factor_code")
        raise InvalidTwoFactorCode()

    lockout.clear(lockout_key, ip)
    request.session.pop(SESSION_PENDING_KEY, None)
    # Re-checked: access may have been removed since the password step.
    memberships = active_memberships_for(user)
    if not memberships and not user.is_staff:
        events.login_refused.send(sender=User, user=user, reason="no_access")
        raise NoAccess()
    session = _complete_login(request, user, memberships, two_factor=method)
    return LoginResult(next_step="done", session=session)


def _complete_login(
    request: HttpRequest, user: User, memberships: list[Membership], two_factor: str | None = None
) -> SessionInfo:
    membership = memberships[0] if len(memberships) == 1 else None
    with transaction.atomic():
        login(request, user)  # also rotates the session key (prevents session fixation)
        request.session.pop(SESSION_PENDING_KEY, None)
        if two_factor:
            mark_two_factor_verified(request, user)
        if membership:
            request.session[SESSION_TENANT_KEY] = str(membership.tenant_id)
        events.logged_in.send(
            sender=User,
            user=user,
            tenant_id=membership.tenant_id if membership else None,
            two_factor=two_factor,
        )
    return SessionInfo(user=user, membership=membership, memberships=memberships)


def mark_two_factor_verified(request: HttpRequest, user: User) -> None:
    """This session has proved the second factor (code step, or it just set 2FA up)."""
    since = two_factor.enabled_since(user)
    if since is not None:
        request.session[SESSION_TWO_FACTOR_KEY] = since.isoformat()


def session_trusted(request: HttpRequest, enabled_since) -> bool:
    """False for a session that never passed the code step since 2FA was (last) switched on:
    e.g. someone logged in with a stolen password before the owner set 2FA up."""
    if enabled_since is None:
        return True
    return request.session.get(SESSION_TWO_FACTOR_KEY) == enabled_since.isoformat()


def select_tenant(request: HttpRequest, user: User, tenant_id: UUID | str) -> SessionInfo:
    membership = get_active_membership(user, tenant_id)
    if membership is None:
        raise TenantNotAvailable()
    with transaction.atomic():
        request.session[SESSION_TENANT_KEY] = str(membership.tenant_id)
        events.tenant_selected.send(sender=User, user=user, tenant_id=membership.tenant_id)
    return SessionInfo(user=user, membership=membership, memberships=active_memberships_for(user))


def describe_session(user: User, membership: Membership | None) -> SessionInfo:
    return SessionInfo(user=user, membership=membership, memberships=active_memberships_for(user))


# --- Password reset -----------------------------------------------------------------------


def request_password_reset(email: str) -> None:
    """Queue a reset email if the account exists. Callers always get the same answer, and the
    email is sent in the background (no timing or error differences)."""
    user = find_user(email)
    if user is None or not user.is_active:
        return
    try:
        send_password_reset_email.delay(str(user.pk))
    except Exception:  # broker down: log it, but never reveal it to the caller
        logger.exception("Could not queue password reset email", extra={"user_id": str(user.pk)})


def confirm_password_reset(uid: str, token: str, new_password: str, ip: str | None = None) -> None:
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError, ValidationError):
        raise InvalidResetLink() from None
    if not default_token_generator.check_token(user, token):
        raise InvalidResetLink()

    try:
        password_validation.validate_password(new_password, user)
    except ValidationError as exc:
        raise DomainError(
            "Choose a stronger password.", code="invalid", fields={"new_password": exc.messages}
        ) from None

    # Changing the password also ends every existing session (session auth hash changes)
    # and makes this reset link unusable.
    with transaction.atomic():
        user.set_password(new_password)
        user.save(update_fields=["password"])
        events.password_reset_completed.send(sender=User, user=user)
    lockout.clear(user.email, ip)  # lifts the account lock, and this device's lock


# --- Bootstrap ----------------------------------------------------------------------------


@transaction.atomic
def create_tenant_with_owner(
    *, name: str, slug: str, owner_email: str, owner_name: str = "", password: str | None
) -> tuple[Tenant, User, bool]:
    """Create an ISP and its owner. Reuses the user if the email already exists.

    Returns (tenant, user, user_was_created).
    """
    tenant = tenants.create_tenant(name=name, slug=slug)

    user = find_user(owner_email)
    created = user is None
    if created:
        user = User(email=owner_email, full_name=owner_name)
        user.full_clean(exclude=["password"])
        if password is not None:
            password_validation.validate_password(password, user)
        user.set_password(password)
        user.save()

    with tenant_context(tenant):
        membership = Membership.objects.create(user=user, role=Role.OWNER)
        events.membership_changed.send(
            sender=Membership,
            membership=membership,
            actor=None,  # created by the platform (command line), not by a person in the app
            before=None,
            after=events.membership_snapshot(membership),
        )
    if created and password is None:
        # No password given: the owner sets one through an emailed link.
        transaction.on_commit(lambda: request_password_reset(user.email))
    return tenant, user, created
