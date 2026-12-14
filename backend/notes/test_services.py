"""Unit tests for note business rules (services.py). Fixtures: backend/conftest.py."""

from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import User
from classrooms.services import ClassNotFound, create_class, join_class, remove_student
from conftest import make_user
from notes import services
from notes.models import Note

pytestmark = pytest.mark.django_db


@pytest.fixture(name="classroom")
def fixture_classroom(teacher, student):
    """A class that `student` has joined."""
    classroom = create_class(teacher, "Biology 101", "Biology")
    join_class(student, classroom.code)
    return classroom


@pytest.fixture(name="classmate")
def fixture_classmate(classroom):
    """Another student of the same class."""
    classmate = make_user("classmate@example.com", User.Role.STUDENT)
    join_class(classmate, classroom.code)
    return classmate


def make_older(*notes):
    """
    Move notes one day into the past. Two saves in a row can get the same time (the Windows
    clock ticks every ~15 ms), so tests that compare times must not rely on it.
    """
    yesterday = timezone.now() - timedelta(days=1)
    Note.objects.filter(pk__in=[note.pk for note in notes]).update(updated_at=yesterday)


def test_create_note_links_it_to_the_student_and_class(student, classroom):
    note = services.create_note(student, classroom.pk, "Эсийн бүтэц")

    saved = Note.objects.get(pk=note.pk)
    assert (saved.student, saved.classroom, saved.body) == (student, classroom, "Эсийн бүтэц")


def test_create_note_refuses_a_class_the_student_has_not_joined(student, other_teacher):
    other_class = create_class(other_teacher, "Chemistry", "Chemistry")

    with pytest.raises(ClassNotFound):
        services.create_note(student, other_class.pk, "note")

    assert not Note.objects.exists()


def test_list_notes_returns_only_own_notes_last_changed_first(student, classmate, classroom):
    first = services.create_note(student, classroom.pk, "first")
    second = services.create_note(student, classroom.pk, "second")
    services.create_note(classmate, classroom.pk, "private")
    assert list(services.list_notes(student)) == [second, first]

    make_older(first, second)
    services.update_note(student, first.pk, "first, changed")

    assert list(services.list_notes(student)) == [first, second]


def test_list_notes_can_be_limited_to_one_class(student, teacher, classroom):
    other_class = create_class(teacher, "Physics 101", "Physics")
    join_class(student, other_class.code)
    note = services.create_note(student, classroom.pk, "biology")
    services.create_note(student, other_class.pk, "physics")

    assert list(services.list_notes(student, classroom.pk)) == [note]


def test_removed_student_keeps_notes_but_cannot_add_more(student, teacher, classroom):
    note = services.create_note(student, classroom.pk, "mine")
    remove_student(teacher, classroom.pk, student.pk)

    assert list(services.list_notes(student)) == [note]
    with pytest.raises(ClassNotFound):
        services.list_notes(student, classroom.pk)
    with pytest.raises(ClassNotFound):
        services.create_note(student, classroom.pk, "another")


def test_update_note_saves_the_new_text_and_time(student, classroom):
    note = services.create_note(student, classroom.pk, "old")
    make_older(note)
    note.refresh_from_db()

    services.update_note(student, note.pk, "new")

    saved = Note.objects.get(pk=note.pk)
    assert saved.body == "new"
    assert saved.updated_at > note.updated_at
    assert saved.created_at == note.created_at


def test_another_students_note_cannot_be_changed_or_deleted(student, classmate, classroom):
    note = services.create_note(student, classroom.pk, "mine")

    with pytest.raises(services.NoteNotFound):
        services.update_note(classmate, note.pk, "hacked")
    with pytest.raises(services.NoteNotFound):
        services.delete_note(classmate, note.pk)

    assert Note.objects.get(pk=note.pk).body == "mine"


def test_delete_note_removes_only_that_note(student, classroom):
    note = services.create_note(student, classroom.pk, "delete me")
    kept = services.create_note(student, classroom.pk, "keep me")

    services.delete_note(student, note.pk)

    assert list(Note.objects.all()) == [kept]
