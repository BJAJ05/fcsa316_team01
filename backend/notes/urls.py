"""URL routes for `notes`, mounted at /api/notes/ in config/urls.py."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.NoteListCreateView.as_view(), name="note-list-create"),
    path("<int:note_id>/", views.NoteDetailView.as_view(), name="note-detail"),
]
