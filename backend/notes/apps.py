"""App configuration for `notes`."""

from django.apps import AppConfig


class NotesConfig(AppConfig):
    """Students' private notes on the subject of a class (US-09)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "notes"
