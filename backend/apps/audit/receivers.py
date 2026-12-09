"""Turns events from other apps into audit entries.

Receivers run inside the sender's transaction (D-063) and let errors propagate, so if the
audit entry can't be saved, the change it describes is rolled back too.
"""

from django.contrib.auth.signals import user_logged_out, user_login_failed
from django.db import transaction
from django.dispatch import receiver

from apps.accounts import events as accounts_events
from apps.accounts.services import active_memberships_for, find_user
from apps.audit.services import record
from apps.core import events as core_events
from apps.tenants import events as tenants_events


def _tenants_of(user) -> list:
    """The ISPs that should see a security event about this person ([None] = platform only)."""
    return [m.tenant_id for m in active_memberships_for(user)] or [None]


@receiver(user_login_failed)
def login_failed(sender, credentials, request=None, **kwargs):
    reason = "locked" if getattr(request, "login_locked", False) else "invalid_credentials"
    user = find_user(credentials.get("username") or "")
    if user is None:
        # The typed "email" isn't kept: people sometimes type a password into that box.
        record("auth.login_failed", details={"reason": reason, "known_account": False})
        return
    with transaction.atomic():  # sent from authenticate(), outside any transaction
        for tenant_id in _tenants_of(user):
            record(
                "auth.login_failed",
                tenant_id=tenant_id,
                object_type="user",
                object_id=user.pk,
                details={"reason": reason, "known_account": True},
            )


@receiver(accounts_events.logged_in)
def logged_in(sender, user, tenant_id, two_factor=None, **kwargs):
    # Not yet in one ISP (works for several): every ISP they work for sees the login, the same
    # rule as failed logins. Platform staff with no ISP get a platform entry.
    details = {"two_factor": two_factor} if two_factor else {}
    for tenant in [tenant_id] if tenant_id else _tenants_of(user):
        record(
            "auth.login",
            tenant_id=tenant,
            actor=user,
            object_type="user",
            object_id=user.pk,
            details=details,
        )


@receiver(accounts_events.two_factor_failed)
def two_factor_failed(sender, user, reason, **kwargs):
    with transaction.atomic():
        for tenant_id in _tenants_of(user):
            record(
                "auth.login_failed",
                tenant_id=tenant_id,
                object_type="user",
                object_id=user.pk,
                details={"reason": reason, "known_account": True},
            )


@receiver(accounts_events.two_factor_changed)
def two_factor_changed(sender, user, actor, change, tenant_id=None, **kwargs):
    action = {
        "enabled": "auth.two_factor_enabled",
        "backup_codes": "auth.backup_codes_regenerated",
        "reset": "staff.two_factor_reset",
    }[change]
    # A reset is done by one ISP (to someone who may be deactivated there): it goes in that
    # ISP's log. The person's own changes go in the log of every ISP they work for.
    for tenant in [tenant_id] if tenant_id else _tenants_of(user):
        record(action, tenant_id=tenant, actor=actor, object_type="user", object_id=user.pk)


@receiver(accounts_events.invitation_changed)
def invitation_changed(sender, invitation, actor, change, **kwargs):
    record(
        f"staff.invitation_{change}",
        tenant_id=invitation.tenant_id,
        actor=actor,
        object_type="invitation",
        object_id=invitation.pk,
        details={"email": invitation.email, "role": invitation.role},
    )


@receiver(accounts_events.login_refused)
def login_refused(sender, user, reason, **kwargs):
    record(
        "auth.login_refused",
        actor=user,
        object_type="user",
        object_id=user.pk,
        details={"reason": reason},
    )


@receiver(accounts_events.tenant_selected)
def tenant_selected(sender, user, tenant_id, **kwargs):
    record(
        "auth.tenant_selected",
        tenant_id=tenant_id,
        actor=user,
        object_type="user",
        object_id=user.pk,
    )


@receiver(user_logged_out)
def logged_out(sender, request, user, **kwargs):
    if user is None:
        return  # wasn't logged in
    membership = getattr(request, "membership", None)
    record(
        "auth.logout",
        tenant_id=membership.tenant_id if membership else None,
        actor=user,
        object_type="user",
        object_id=user.pk,
    )


@receiver(accounts_events.password_reset_completed)
def password_reset_completed(sender, user, **kwargs):
    for tenant_id in _tenants_of(user):
        record(
            "auth.password_reset",
            tenant_id=tenant_id,
            actor=user,
            object_type="user",
            object_id=user.pk,
        )


@receiver(accounts_events.membership_changed)
def membership_changed(sender, membership, actor, before, after, **kwargs):
    record(
        "staff.added" if before is None else "staff.changed",
        tenant_id=membership.tenant_id,
        actor=actor,
        object_type="membership",
        object_id=membership.pk,
        before=before,
        after=after,
    )


@receiver(tenants_events.tenant_created)
def tenant_created(sender, tenant, actor, after, **kwargs):
    record(
        "tenant.created",
        tenant_id=tenant.pk,
        actor=actor,
        object_type="tenant",
        object_id=tenant.pk,
        after=after,
    )


@receiver(tenants_events.tenant_updated)
def tenant_updated(sender, tenant, actor, before, after, **kwargs):
    record(
        "tenant.updated",
        tenant_id=tenant.pk,
        actor=actor,
        object_type="tenant",
        object_id=tenant.pk,
        before=before,
        after=after,
    )


@receiver(core_events.platform_settings_changed)
def platform_settings_changed(sender, actor, before, after, **kwargs):
    record(
        "platform.settings_updated",  # platform-only: no ISP sees it
        actor=actor,
        object_type="platform_settings",
        object_id=1,
        before=before,
        after=after,
    )
