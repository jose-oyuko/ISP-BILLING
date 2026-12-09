"""Two-factor login with an authenticator app (TOTP, RFC 6238), decision D-067.

- Owners, admins and platform staff must use it (roles.TWO_FACTOR_ROLES); anyone may.
- Codes from 30 seconds either side are accepted (phone clocks drift), and each code works
  once (`last_used_step`), so a code seen over someone's shoulder can't be reused.
- Ten single-use backup codes for a lost phone; only their hashes are stored.
- Nothing is ever deleted: a reset replaces the secret and spends the old backup codes.
"""

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from datetime import datetime

import pyotp
import segno
from django.db import transaction
from django.db.models import Exists
from django.utils import timezone

from apps.accounts import events, lockout
from apps.accounts.exceptions import AccountLocked, InvalidTwoFactorCode, TwoFactorAlreadyEnabled
from apps.accounts.models import BackupCode, Membership, TwoFactorDevice, User
from apps.accounts.roles import TWO_FACTOR_ROLES
from apps.core.branding import product_name

STEP_SECONDS = 30
BACKUP_CODE_COUNT = 10
_BACKUP_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i look-alikes


# --- Who needs it ---------------------------------------------------------------------------


def is_enabled(user: User) -> bool:
    return TwoFactorDevice.objects.filter(user=user, confirmed_at__isnull=False).exists()


def enabled_for(user_ref) -> Exists:
    """is_enabled() as a query expression, so a list of people needs one query, not one each.
    `user_ref` is e.g. OuterRef("user")."""
    return Exists(TwoFactorDevice.objects.filter(user=user_ref, confirmed_at__isnull=False))


def is_required(user: User, membership: Membership | None) -> bool:
    return user.is_staff or (membership is not None and membership.role in TWO_FACTOR_ROLES)


def enabled_since(user: User) -> datetime | None:
    """When 2FA was (last) switched on, or None when it's off. Sessions remember this value
    when they pass the code step, so a session from before it was switched on (or set up
    again after a reset) is no longer trusted (see TenantMiddleware)."""
    return (
        TwoFactorDevice.objects.filter(user=user, confirmed_at__isnull=False)
        .values_list("confirmed_at", flat=True)
        .first()
    )


def setup_required(user: User, membership: Membership | None, enabled: bool | None = None) -> bool:
    """True when this person must set up 2FA before doing anything else."""
    if enabled is None:
        enabled = is_enabled(user)
    return is_required(user, membership) and not enabled


# --- Setting it up --------------------------------------------------------------------------


@dataclass
class SetupInfo:
    secret: str
    otpauth_uri: str
    qr_code: str  # an SVG data: URI, drawn on our server so the secret never leaves it


def start_setup(user: User) -> SetupInfo:
    """A new secret for the person to scan. 2FA isn't on until confirm_setup() succeeds."""
    with transaction.atomic():
        device = TwoFactorDevice.objects.select_for_update().filter(user=user).first()
        if device and device.is_enabled:
            raise TwoFactorAlreadyEnabled()
        device = device or TwoFactorDevice(user=user)
        device.secret = pyotp.random_base32()
        device.save()
    uri = pyotp.TOTP(device.secret).provisioning_uri(name=user.email, issuer_name=product_name())
    qr = segno.make(uri, error="m").svg_data_uri(scale=5, border=2, dark="#0a2540")
    return SetupInfo(secret=device.secret, otpauth_uri=uri, qr_code=qr)


@transaction.atomic
def confirm_setup(user: User, code: str) -> list[str]:
    """Switch 2FA on once the app's code matches. Returns the backup codes (shown once)."""
    device = TwoFactorDevice.objects.select_for_update().filter(user=user).first()
    if device is None:
        raise InvalidTwoFactorCode("Start the setup again.")
    if device.is_enabled:
        raise TwoFactorAlreadyEnabled()
    if not _check_totp(device, code):
        raise InvalidTwoFactorCode()
    device.confirmed_at = timezone.now()
    device.save()
    codes = _new_backup_codes(user)
    events.two_factor_changed.send(sender=User, user=user, actor=user, change="enabled")
    return codes


def regenerate_backup_codes(user: User, code: str, ip: str) -> list[str]:
    """New backup codes (the old ones stop working). Needs a code from the app, with the same
    lockout as the login code step: new backup codes are a lasting way past 2FA, so they
    mustn't be guessable from a stolen session either."""
    lockout_key = f"2fa:{user.email}"
    if not lockout.register_attempt(lockout_key, ip):
        events.two_factor_failed.send(sender=User, user=user, reason="locked")
        raise AccountLocked()
    codes = _regenerate(user, code)
    if codes is None:
        # Audited outside the transaction above, so the record isn't rolled back.
        events.two_factor_failed.send(sender=User, user=user, reason="invalid_two_factor_code")
        raise InvalidTwoFactorCode()
    lockout.clear(lockout_key, ip)
    return codes


@transaction.atomic
def _regenerate(user: User, code: str) -> list[str] | None:
    device = TwoFactorDevice.objects.select_for_update().filter(user=user).first()
    if device is None or not device.is_enabled or not _check_totp(device, code):
        return None
    codes = _new_backup_codes(user)
    events.two_factor_changed.send(sender=User, user=user, actor=user, change="backup_codes")
    return codes


@transaction.atomic
def reset(user: User, actor: User, tenant_id=None) -> None:
    """Switch someone's 2FA off (lost phone). If their role needs it, they must set it up
    again at their next request. Called by accounts.team, which checks who may do this."""
    device = TwoFactorDevice.objects.select_for_update().filter(user=user).first()
    if device is not None:
        device.secret = pyotp.random_base32()  # the old app's codes stop working
        device.confirmed_at = None
        device.save()
    _spend_backup_codes(user)
    events.two_factor_changed.send(
        sender=User, user=user, actor=actor, change="reset", tenant_id=tenant_id
    )


# --- Checking a code at login ---------------------------------------------------------------


@transaction.atomic
def verify(user: User, code: str) -> str | None:
    """Check a login code. Returns "totp" or "backup_code" when it's right, else None."""
    device = TwoFactorDevice.objects.select_for_update().filter(user=user).first()
    if device is None or not device.is_enabled:
        return None
    if _check_totp(device, code):
        return "totp"
    if _use_backup_code(user, code):
        return "backup_code"
    return None


def _check_totp(device: TwoFactorDevice, code: str) -> bool:
    """Right code for now (or 30 s either side), and not used before. Caller holds the lock."""
    code = "".join(code.split())
    if not (len(code) == 6 and code.isascii() and code.isdigit()):
        return False
    totp = pyotp.TOTP(device.secret)
    current = int(time.time()) // STEP_SECONDS
    for step in (current - 1, current, current + 1):
        if step > device.last_used_step and hmac.compare_digest(totp.at(step * STEP_SECONDS), code):
            device.last_used_step = step
            device.save(update_fields=["last_used_step"])
            return True
    return False


# --- Backup codes ---------------------------------------------------------------------------


def _hash(code: str) -> str:
    normalised = "".join(code.split()).replace("-", "").lower()
    return hashlib.sha256(normalised.encode()).hexdigest()


def _new_backup_codes(user: User) -> list[str]:
    _spend_backup_codes(user)
    codes = []
    for _ in range(BACKUP_CODE_COUNT):
        raw = "".join(secrets.choice(_BACKUP_ALPHABET) for _ in range(10))
        codes.append(f"{raw[:5]}-{raw[5:]}")
    BackupCode.objects.bulk_create(BackupCode(user=user, code_hash=_hash(c)) for c in codes)
    return codes


def _spend_backup_codes(user: User) -> None:
    BackupCode.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())


def _use_backup_code(user: User, code: str) -> bool:
    updated = BackupCode.objects.filter(
        user=user, code_hash=_hash(code), used_at__isnull=True
    ).update(used_at=timezone.now())
    return updated == 1


def unused_backup_codes(user: User) -> int:
    return BackupCode.objects.filter(user=user, used_at__isnull=True).count()
