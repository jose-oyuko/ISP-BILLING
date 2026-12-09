import time

import factory
import pyotp
from django.utils import timezone

from apps.accounts.models import Membership, TwoFactorDevice, User
from apps.accounts.roles import TWO_FACTOR_ROLES, Role
from apps.core.tenancy import tenant_context

PASSWORD = "Correct-Horse-Battery-9"


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"person{n}@example.com")
    full_name = factory.Sequence(lambda n: f"Person {n}")
    password = factory.PostGenerationMethodCall("set_password", PASSWORD)

    @factory.post_generation
    def _save(obj, create, extracted, **kwargs):  # noqa: N805
        if create:
            obj.save()


def make_member(
    tenant,
    role: str = Role.OWNER,
    user: User | None = None,
    two_factor: bool | None = None,
    **fields,
) -> Membership:
    """A team member. Owners and admins get two-factor login switched on (as they must have
    it to use the API) unless two_factor=False."""
    user = user or UserFactory()
    if two_factor if two_factor is not None else role in TWO_FACTOR_ROLES:
        enable_two_factor(user)
    with tenant_context(tenant):
        return Membership.objects.create(user=user, role=role, **fields)


def enable_two_factor(user: User) -> TwoFactorDevice:
    device, _ = TwoFactorDevice.objects.update_or_create(
        user=user, defaults={"secret": pyotp.random_base32(), "confirmed_at": timezone.now()}
    )
    return device


def next_code(user: User) -> str:
    """A valid code the server hasn't seen yet (each code works once)."""
    device = TwoFactorDevice.objects.get(user=user)
    step = max(int(time.time()) // 30 - 1, device.last_used_step + 1)
    return pyotp.TOTP(device.secret).at(step * 30)


def platform_staff(**fields) -> User:
    user = UserFactory(is_staff=True, **fields)
    enable_two_factor(user)
    return user
