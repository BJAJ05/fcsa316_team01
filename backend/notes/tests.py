"""API tests for /api/notes/ (US-09). Fixtures: backend/conftest.py."""

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from classrooms.services import create_class, join_class
from conftest import logged_in_client, make_user
from notes.models import Note
from notes.serializers import MAX_BODY_LENGTH

pytestmark = pytest.mark.django_db

NOTES_URL = "/api/notes/"


def note_url(note):
    """URL of one note."""
    return f"{NOTES_URL}{note.pk}/"


@pytest.fixture(name="classroom")
def fixture_classroom(teacher, student):
    """A class that `student` has joined."""
    classroom = create_class(teacher, "Биологи 10а", "Биологи")
    join_class(student, classroom.code)
    return classroom


@pytest.fixture(name="note")
def fixture_note(student, classroom):
    """A saved note of `student`."""
    return Note.objects.create(student=student, classroom=classroom, body="Эс")


def test_saved_note_is_linked_to_the_subject_and_appears_in_the_list(student_api, classroom):
    created = student_api.post(
        NOTES_URL, {"classroom": classroom.pk, "body": "Эсийн бүтэц\nЦөм"}, format="json"
    )

    assert created.status_code == 201
    assert created.data["classroom"] == classroom.pk
    assert created.data["classroom_name"] == "Биологи 10а"
    assert created.data["subject"] == "Биологи"
    assert created.data["body"] == "Эсийн бүтэц\nЦөм"
    assert student_api.get(NOTES_URL).json() == [created.json()]
    assert student_api.get(NOTES_URL, {"classroom": classroom.pk}).json() == [created.json()]


@pytest.mark.parametrize("body", ["", "  \n ", None])
def test_empty_note_is_not_saved(student_api, classroom, body):
    response = student_api.post(
        NOTES_URL, {"classroom": classroom.pk, "body": body}, format="json"
    )

    assert response.status_code == 400
    assert response.json() == {"body": ["Тэмдэглэлээ бичнэ үү."]}
    assert not Note.objects.exists()


def test_too_long_note_is_not_saved(student_api, classroom):
    response = student_api.post(
        NOTES_URL,
        {"classroom": classroom.pk, "body": "x" * (MAX_BODY_LENGTH + 1)},
        format="json",
    )

    assert response.status_code == 400
    assert response.json() == {"body": ["Тэмдэглэл 10000 тэмдэгтээс урт байж болохгүй."]}


def test_note_needs_a_class(student_api):
    response = student_api.post(NOTES_URL, {"body": "note"}, format="json")

    assert response.status_code == 400
    assert response.json() == {"classroom": ["Ангийг сонгоно уу."]}


def test_class_the_student_has_not_joined_is_not_found(student_api, other_teacher):
    other_class = create_class(other_teacher, "Хими", "Хими")

    created = student_api.post(
        NOTES_URL, {"classroom": other_class.pk, "body": "note"}, format="json"
    )
    listed = student_api.get(NOTES_URL, {"classroom": other_class.pk})

    assert created.status_code == listed.status_code == 404
    assert created.json() == listed.json() == {"detail": "Анги олдсонгүй."}


def test_list_rejects_an_invalid_class_id(student_api):
    response = student_api.get(NOTES_URL, {"classroom": "abc"})

    assert response.status_code == 400
    assert response.json() == {"classroom": ["Ангийг сонгоно уу."]}


def test_student_can_change_the_text_but_not_the_class(student_api, teacher, note):
    other_class = create_class(teacher, "Физик", "Физик")

    response = student_api.patch(
        note_url(note), {"body": "Эс ба цөм", "classroom": other_class.pk}, format="json"
    )

    assert response.status_code == 200
    assert response.data["body"] == "Эс ба цөм"
    assert response.data["classroom"] == note.classroom_id


def test_note_cannot_be_changed_to_empty(student_api, note):
    response = student_api.patch(note_url(note), {"body": " "}, format="json")

    assert response.status_code == 400
    note.refresh_from_db()
    assert note.body == "Эс"


def test_student_can_delete_a_note(student_api, note):
    assert student_api.delete(note_url(note)).status_code == 204
    assert not Note.objects.exists()


def test_classmate_cannot_see_change_or_delete_the_note(classroom, note):
    classmate = make_user("classmate@example.com", User.Role.STUDENT)
    join_class(classmate, classroom.code)
    api = logged_in_client(classmate)

    changed = api.patch(note_url(note), {"body": "x"}, format="json")
    deleted = api.delete(note_url(note))

    assert api.get(NOTES_URL).json() == []
    assert changed.status_code == deleted.status_code == 404
    assert changed.json() == deleted.json() == {"detail": "Тэмдэглэл олдсонгүй."}
    assert Note.objects.filter(pk=note.pk, body="Эс").exists()


@pytest.mark.parametrize("client_fixture, status", [("teacher_api", 403), ("anonymous", 401)])
def test_only_students_may_use_notes(request, note, client_fixture, status):
    # Even the class's own teacher cannot read students' notes: they are private.
    anonymous = client_fixture == "anonymous"
    api = APIClient() if anonymous else request.getfixturevalue(client_fixture)

    assert api.get(NOTES_URL).status_code == status
    assert api.post(NOTES_URL, {}, format="json").status_code == status
    assert api.patch(note_url(note), {"body": "x"}, format="json").status_code == status
    assert api.delete(note_url(note)).status_code == status
