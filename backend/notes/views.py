"""
Presentation / API layer for `notes` (US-09).

Views check permissions, validate input with serializers and call functions in
`services.py`. Keep business logic out of views.
"""

from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStudent
from classrooms.services import ClassNotFound

from . import services
from .serializers import (
    NoteCreateSerializer,
    NoteQuerySerializer,
    NoteSerializer,
    NoteUpdateSerializer,
)

CLASS_NOT_FOUND_MESSAGE = "Анги олдсонгүй."
NOTE_NOT_FOUND_MESSAGE = "Тэмдэглэл олдсонгүй."


class NoteListCreateView(APIView):
    """
    GET  /api/notes/                → all notes of the student (their personal list).
    GET  /api/notes/?classroom=<id> → only those on one joined class's subject.
    POST /api/notes/                → save a new note.
    """

    permission_classes = [IsStudent]

    def get(self, request):
        """List the student's own notes, last changed first."""
        query = NoteQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        try:
            notes = services.list_notes(request.user, query.validated_data["classroom"])
        except ClassNotFound as exc:
            raise NotFound(CLASS_NOT_FOUND_MESSAGE) from exc
        return Response(NoteSerializer(notes, many=True).data)

    def post(self, request):
        """Save a note on the subject of a class the student has joined."""
        serializer = NoteCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            note = services.create_note(request.user, data["classroom"], data["body"])
        except ClassNotFound as exc:
            raise NotFound(CLASS_NOT_FOUND_MESSAGE) from exc
        return Response(NoteSerializer(note).data, status=status.HTTP_201_CREATED)


class NoteDetailView(APIView):
    """
    PATCH  /api/notes/<id>/ → the student changes the text of their own note.
    DELETE /api/notes/<id>/ → the student deletes it.
    """

    permission_classes = [IsStudent]

    def patch(self, request, note_id):
        """Change the note's text."""
        serializer = NoteUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            note = services.update_note(request.user, note_id, serializer.validated_data["body"])
        except services.NoteNotFound as exc:
            raise NotFound(NOTE_NOT_FOUND_MESSAGE) from exc
        return Response(NoteSerializer(note).data)

    def delete(self, request, note_id):
        """Delete the note."""
        try:
            services.delete_note(request.user, note_id)
        except services.NoteNotFound as exc:
            raise NotFound(NOTE_NOT_FOUND_MESSAGE) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)
