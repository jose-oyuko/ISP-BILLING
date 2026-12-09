"""News from the accounts app, for apps above it (mainly audit).

These are sent synchronously, INSIDE the transaction that makes the change (decision D-063),
so a change and its audit entry are saved together or not at all. Failed logins and logouts
use Django's own `user_login_failed` / `user_logged_out` signals, which every login path sends.
"""

from django.dispatch import Signal

# user, tenant_id (None when the user must still choose an ISP, or is platform staff),
# two_factor ("totp", "backup_code" or None)
logged_in = Signal()
# user, reason: right password but not allowed in (e.g. "no_access")
login_refused = Signal()
# user, tenant_id
tenant_selected = Signal()
# user
password_reset_completed = Signal()
# membership, actor (User or None for system), before (dict or None when added), after (dict)
membership_changed = Signal()
# user, reason: a wrong or locked-out two-factor code (login, or making new backup codes)
two_factor_failed = Signal()
# user, actor, change: "enabled" | "backup_codes" | "reset"; tenant_id: the ISP that reset it
two_factor_changed = Signal()
# invitation, actor, change: "sent" | "resent" | "revoked"
invitation_changed = Signal()


def membership_snapshot(membership) -> dict:
    """What the audit log keeps about a staff membership."""
    return {
        "user_id": str(membership.user_id),
        "email": membership.user.email,
        "role": membership.role,
        "is_active": membership.is_active,
    }
