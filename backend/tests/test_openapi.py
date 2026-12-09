"""The committed openapi.yaml is the contract the dashboard's types are generated from."""

from pathlib import Path

from django.conf import settings
from drf_spectacular.generators import SchemaGenerator
from drf_spectacular.renderers import OpenApiYamlRenderer


def test_committed_schema_is_up_to_date():
    schema = SchemaGenerator().get_schema(request=None, public=True)
    current = OpenApiYamlRenderer().render(schema, renderer_context={}).decode()
    committed = (Path(settings.BASE_DIR) / "openapi.yaml").read_text(encoding="utf-8")
    assert current == committed, (
        "API changed: run `python manage.py spectacular --file openapi.yaml`, "
        "then `npm run api:types` in frontend/dashboard."
    )
