"""
Business layer for `notes` (US-09).

A student writes notes on the subject of a class they have joined. Notes are private: every
function only reaches the notes of the student it is given, never those of someone else.
"""

from classrooms.services import get_class

from .models import Note


class NoteNotFound(Exception):
    """No note with that id, or a note of another student."""


def list_notes(student, class_id=None):
    """
    The student's own notes, last changed first: all of them, or those of one joined class
    (raises ClassNotFound for any other class). The full list keeps the notes of classes the
    student was removed from, because the notes belong to the student.
    """
    notes = Note.objects.filter(student=student).select_related("classroom")
    if class_id is not None:
        notes = notes.filter(classroom=get_class(student, class_id))
    return notes


def get_note(student, note_id):
    """One of the student's own notes. Raises NoteNotFound for any other note."""
    try:
        return list_notes(student).get(pk=note_id)
    except Note.DoesNotExist as error:
        raise NoteNotFound(note_id) from error


def create_note(student, class_id, body):
    """Save a note on the subject of a class the student has joined (raises ClassNotFound)."""
    classroom = get_class(student, class_id)
    return Note.objects.create(student=student, classroom=classroom, body=body)


def update_note(student, note_id, body):
    """Change the text of the student's own note (raises NoteNotFound for any other)."""
    note = get_note(student, note_id)
    note.body = body
    note.save(update_fields=["body", "updated_at"])
    return note


def delete_note(student, note_id):
    """Delete the student's own note (raises NoteNotFound for any other)."""
    get_note(student, note_id).delete()
