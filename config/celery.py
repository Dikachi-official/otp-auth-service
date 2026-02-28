import os
from celery import Celery

# Tell Celery where Django settings are
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("authentication_service")

# Load config from Django settings (anything starting with CELERY_)
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks.py in all installed apps
app.autodiscover_tasks()