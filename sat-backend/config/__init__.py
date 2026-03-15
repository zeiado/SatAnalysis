# Expose Celery app for Django to pick up
from .celery import app as celery_app

__all__ = ('celery_app',)
