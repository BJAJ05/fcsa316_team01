"""Register assignment models with the Django admin (/admin/)."""

from django.contrib import admin

from .models import Assignment, Attachment, Choice, Question


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    """Assignments of every class, with their due dates (US-05)."""

    list_display = ("title", "classroom", "due_date", "created_at")
    list_filter = ("classroom",)
    search_fields = ("title", "classroom__name", "classroom__code")


class ChoiceInline(admin.TabularInline):
    """The options of a multiple-choice question, edited on the question's page."""

    model = Choice
    extra = 0


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    """Questions of every assignment, with their options (US-06)."""

    list_display = ("text", "assignment", "kind", "points", "position")
    list_filter = ("kind",)
    search_fields = ("text", "assignment__title")
    inlines = [ChoiceInline]


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    """
    Attached files (US-14): look up or delete only. Uploads go through the API, which validates
    them, and stored files have no public URL that the admin could link to.
    """

    list_display = ("name", "assignment", "size", "created_at")
    search_fields = ("name", "assignment__title")
    fields = ("assignment", "name", "size", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request):
        return False
