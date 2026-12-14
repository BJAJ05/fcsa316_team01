"""Register the Note model with the Django admin (/admin/)."""

from django.contrib import admin

from .models import Note


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    """Who wrote a note and when (US-09). The private text is not shown in the list."""

    list_display = ("pk", "student", "classroom", "updated_at")
    search_fields = ("student__email", "classroom__name")
