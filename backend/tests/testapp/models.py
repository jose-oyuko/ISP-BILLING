from django.db import models

from apps.core.fields import EncryptedTextField
from apps.core.models import TenantModel


class Widget(TenantModel):
    name = models.CharField(max_length=100)
    secret = EncryptedTextField(blank=True, null=True)

    def __str__(self) -> str:
        return self.name
