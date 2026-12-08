import factory

from apps.accounts.models import Membership, User
from apps.accounts.roles import Role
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


def make_member(tenant, role: str = Role.OWNER, user: User | None = None, **fields) -> Membership:
    user = user or UserFactory()
    with tenant_context(tenant):
        return Membership.objects.create(user=user, role=role, **fields)
