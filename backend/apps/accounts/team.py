"""Managing an ISP's team: invitations, roles, deactivation and 2FA resets (decision D-068).

Rules, checked here (not only in the dashboard):
- Only owners can add, change, deactivate or reset owners. Admins manage everyone else.
- Nobody changes their own role or deactivates themselves.
- An ISP always keeps at least one active owner.
- People are deactivated, never deleted (D-044).
"""

import hashlib
import secrets
from datetime import timedelta
from uuid import UUID

from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts import events, two_factor
from apps.accounts.exceptions import (
    AccountLocked,
    InvalidCredentials,
    InvitationNotValid,
    MemberNotFound,
    NotAllowed,
)
from apps.accounts.models import Invitation, Membership, User
from apps.accounts.roles import Role
from apps.core import events as core_events
from apps.core.exceptions import DomainError
from apps.core.tenancy import tenant_context, unscoped

INVITATION_DAYS = 7


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _check_can_manage(actor: Membership, role: str) -> None:
    if role == Role.OWNER and actor.role != Role.OWNER:
        raise NotAllowed("Only an owner can add or change owners.")


# --- Invitations ----------------------------------------------------------------------------


@transaction.atomic
def invite(actor: Membership, email: str, role: str) -> Invitation:
    """Invite someone by email. The email (with the link) is sent by a background task."""
    email = email.strip().lower()
    _check_can_manage(actor, role)
    if Membership.objects.filter(user__email=email, is_active=True).exists():
        raise DomainError("This person is already on your team.", code="already_member")
    if _pending_invitations().filter(email=email).exists():
        raise DomainError(
            "This person already has a pending invitation. Resend it instead.",
            code="already_invited",
        )
    invitation = Invitation.objects.create(
        email=email,
        role=role,
        token_hash=hash_token(secrets.token_urlsafe(32)),  # replaced when the email is sent
        invited_by=actor.user,
        expires_at=timezone.now() + timedelta(days=INVITATION_DAYS),
    )
    events.invitation_changed.send(
        sender=Invitation, invitation=invitation, actor=actor.user, change="sent"
    )
    _queue_email(invitation)
    return invitation


@transaction.atomic
def resend(actor: Membership, invitation_id: UUID) -> Invitation:
    """A fresh link and seven more days. The old link stops working now, even if the new
    email can't be sent (the email task makes the new link)."""
    invitation = _pending(invitation_id)
    _check_can_manage(actor, invitation.role)
    invitation.expires_at = timezone.now() + timedelta(days=INVITATION_DAYS)
    invitation.token_hash = hash_token(secrets.token_urlsafe(32))
    invitation.save(update_fields=["expires_at", "token_hash"])
    events.invitation_changed.send(
        sender=Invitation, invitation=invitation, actor=actor.user, change="resent"
    )
    _queue_email(invitation)
    return invitation


@transaction.atomic
def revoke(actor: Membership, invitation_id: UUID) -> Invitation:
    invitation = _pending(invitation_id)
    _check_can_manage(actor, invitation.role)
    invitation.revoked_at = timezone.now()
    invitation.save(update_fields=["revoked_at"])
    events.invitation_changed.send(
        sender=Invitation, invitation=invitation, actor=actor.user, change="revoked"
    )
    return invitation


def _pending_invitations():
    return Invitation.objects.filter(
        accepted_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now()
    )


def _pending(invitation_id: UUID) -> Invitation:
    invitation = Invitation.objects.select_for_update().filter(pk=invitation_id).first()
    if invitation is None or not invitation.is_pending:
        raise InvitationNotValid()
    return invitation


def _queue_email(invitation: Invitation) -> None:
    from apps.accounts.tasks import send_invitation_email

    tenant_id, invitation_id = str(invitation.tenant_id), str(invitation.pk)
    core_events.on_commit(lambda: send_invitation_email.delay(tenant_id, invitation_id))


def issue_link_token(invitation: Invitation) -> str:
    """A new secret for the emailed link; only its hash is kept. Called by the email task."""
    token = secrets.token_urlsafe(32)
    invitation.token_hash = hash_token(token)
    invitation.save(update_fields=["token_hash"])
    return token


def find_invitation(token: str) -> Invitation | None:
    """The pending invitation for a link, from any ISP. unscoped(): the visitor isn't logged
    in, so no ISP is selected yet; the secret token is what identifies the invitation."""
    with unscoped():
        invitation = (
            Invitation.objects.select_related("tenant").filter(token_hash=hash_token(token)).first()
        )
    if invitation is None or not invitation.is_pending or invitation.tenant.is_suspended:
        return None
    return invitation


def accept(
    request: HttpRequest, token: str, password: str, full_name: str = "", ip: str = ""
) -> User:
    """Join the team. New people choose a name and password; people who already have an
    account confirm with their password (the same lockout applies as at login)."""
    invitation = find_invitation(token)
    if invitation is None:
        raise InvitationNotValid()

    # The password is checked before the transaction, so a failed attempt's audit entry
    # (written by the login-failed signal) isn't rolled back with it.
    user = User.objects.filter(email=invitation.email).first()
    if user is not None and authenticate(request, username=user.email, password=password) is None:
        if getattr(request, "login_locked", False):
            raise AccountLocked()
        raise InvalidCredentials("That isn't the password for this account.")

    with transaction.atomic(), tenant_context(invitation.tenant_id):
        invitation = Invitation.objects.select_for_update().get(pk=invitation.pk)
        if not invitation.is_pending:
            raise InvitationNotValid()

        if user is None:
            user = _create_invited_user(invitation.email, full_name, password)

        membership = Membership.objects.filter(user=user).first()
        before = events.membership_snapshot(membership) if membership else None
        if membership is None:
            membership = Membership(user=user)
        membership.role = invitation.role
        membership.is_active = True
        membership.save()

        invitation.accepted_at = timezone.now()
        invitation.accepted_by = user
        invitation.save(update_fields=["accepted_at", "accepted_by"])
        events.membership_changed.send(
            sender=Membership,
            membership=membership,
            actor=user,
            before=before,
            after=events.membership_snapshot(membership),
        )
    return user


def _create_invited_user(email: str, full_name: str, password: str) -> User:
    user = User(email=email, full_name=full_name.strip())
    try:
        password_validation.validate_password(password, user)
    except ValidationError as exc:
        raise DomainError(
            "Choose a stronger password.", code="invalid", fields={"password": exc.messages}
        ) from None
    user.set_password(password)
    try:
        with transaction.atomic():
            user.save()
    except IntegrityError:
        # Someone accepted another invitation for this email a moment ago.
        raise DomainError(
            "An account with this email was just created. Reload the page and enter its "
            "password to accept.",
            code="account_exists",
        ) from None
    return user


# --- Changing people ------------------------------------------------------------------------


@transaction.atomic
def change_member(
    actor: Membership,
    membership_id: UUID,
    *,
    role: str | None = None,
    is_active: bool | None = None,
) -> Membership:
    # Lock the active owners first, always in the same order, so two owners changing each
    # other at once wait in line instead of deadlocking; the last-owner check below then
    # sees the true count.
    list(
        Membership.objects.select_for_update()
        .filter(role=Role.OWNER, is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    member = (
        Membership.objects.select_for_update()
        .select_related("user")
        .filter(pk=membership_id)
        .first()
    )
    if member is None:
        raise MemberNotFound()
    if member.pk == actor.pk:
        raise NotAllowed("You can't change your own role or access. Ask another owner.")
    _check_can_manage(actor, member.role)
    if role is not None:
        _check_can_manage(actor, role)

    before = events.membership_snapshot(member)
    if role is not None:
        member.role = role
    if is_active is not None:
        member.is_active = is_active

    losing_owner = (
        before["role"] == Role.OWNER
        and before["is_active"]
        and (member.role != Role.OWNER or not member.is_active)
    )
    if losing_owner:
        other_owners = Membership.objects.filter(role=Role.OWNER, is_active=True).exclude(
            pk=member.pk
        )
        if not other_owners.exists():
            raise DomainError("Your ISP must keep at least one active owner.", code="last_owner")

    after = events.membership_snapshot(member)
    if after != before:
        member.save()
        events.membership_changed.send(
            sender=Membership, membership=member, actor=actor.user, before=before, after=after
        )
    return member


def reset_member_two_factor(actor: Membership, membership_id: UUID) -> None:
    """For a lost phone. Only for people who work for this ISP alone: their two-factor login
    protects every ISP they work for, so this ISP mustn't be able to switch it off for others
    (and never for platform staff). Those cases go to platform support (phase 12.1)."""
    member = Membership.objects.select_related("user").filter(pk=membership_id).first()
    if member is None:
        raise MemberNotFound()
    if member.pk == actor.pk:
        raise NotAllowed("Use one of your backup codes, or ask another owner.")
    _check_can_manage(actor, member.role)
    with unscoped():
        elsewhere = Membership.objects.filter(user=member.user).exclude(tenant_id=member.tenant_id)
        works_elsewhere = elsewhere.exists()
    if works_elsewhere or member.user.is_staff:
        raise NotAllowed(
            "This person also works for another ISP. Ask platform support to reset it."
        )
    two_factor.reset(member.user, actor=actor.user, tenant_id=member.tenant_id)
