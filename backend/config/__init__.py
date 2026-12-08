# Load Celery when Django starts so tasks are registered with the app.
from .celery import app as celery_app

__all__ = ("celery_app",)
