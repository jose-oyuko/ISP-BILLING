from celery import shared_task
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from apps.accounts.models import Invitation, User
from apps.core.branding import product_name
from apps.core.tenancy import tenant_context


@shared_task(autoretry_for=(OSError,), retry_backoff=30, max_retries=3)
def send_password_reset_email(user_id: str) -> None:
    """Email a reset link. Runs in the background so the API answers in the same time whether
    or not the account exists, and an email outage never shows up as an API error."""
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
    minutes = settings.PASSWORD_RESET_TIMEOUT // 60
    send_mail(
        subject=" ".join(f"Set your {product_name()} password".split()),
        message=(
            "Someone asked to set or reset the password for this account.\n\n"
            f"To choose a new password, open this link within {minutes} minutes:\n{link}\n\n"
            "If you didn't ask for this, you can ignore this email."
        ),
        from_email=None,
        recipient_list=[user.email],
    )


@shared_task(autoretry_for=(OSError,), retry_backoff=30, max_retries=3)
def send_invitation_email(tenant_id: str, invitation_id: str) -> None:
    """Email the invitation link. A fresh secret is made here, so the link exists only in the
    email (the database keeps its hash). Resending makes a new link and retires the old one."""
    from apps.accounts.team import INVITATION_DAYS, issue_link_token

    with tenant_context(tenant_id):
        invitation = (
            Invitation.objects.select_related("tenant", "invited_by")
            .filter(pk=invitation_id)
            .first()
        )
        if invitation is None or not invitation.is_pending:
            return
        token = issue_link_token(invitation)
    product = product_name()
    inviter = invitation.invited_by.full_name or invitation.invited_by.email
    link = f"{settings.FRONTEND_URL}/accept-invite?token={token}"
    send_mail(
        subject=" ".join(f"Join {invitation.tenant.name} on {product}".split()),
        message=(
            f"{inviter} invited you to join {invitation.tenant.name} on {product} "
            f"as {invitation.get_role_display()}.\n\n"
            f"To accept, open this link within {INVITATION_DAYS} days:\n{link}\n\n"
            "If you weren't expecting this, you can ignore this email."
        ),
        from_email=None,
        recipient_list=[invitation.email],
    )
