import factory

from apps.tenants.models import Tenant


class TenantFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Tenant

    name = factory.Sequence(lambda n: f"ISP {n}")
    slug = factory.Sequence(lambda n: f"isp-{n}")
    status = Tenant.Status.ACTIVE
