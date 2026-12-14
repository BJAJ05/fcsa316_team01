"""Data Access layer for `notes`: students' private notes (US-09)."""

from django.conf import settings
from django.db import models

from classrooms.models import Classroom


class Note(models.Model):
    """A student's private note on the subject of a class they joined."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notes"
    )
    # The subject (topic) of a note is the subject of its class: Classroom.subject.
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="notes")
    body = models.TextField("body")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]

    def __str__(self):
        return self.body[:50]
