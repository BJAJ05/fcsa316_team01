"""Tests for files attached to assignments (US-14). Fixtures: backend/conftest.py."""

from datetime import timedelta
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from assignments import serializers, services
from assignments.models import Assignment, Attachment
from classrooms.services import create_class, join_class, remove_student
from conftest import logged_in_client

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.7\n% a tiny test document\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
TYPE_MESSAGE = "Зөвхөн PDF эсвэл PNG файл хавсаргана уу."


@pytest.fixture(name="media", autouse=True)
def fixture_media(settings, tmp_path):
    """Store uploads in a temporary folder instead of backend/media/."""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture(name="classroom")
def fixture_classroom(teacher):
    """A class taught by `teacher`."""
    return create_class(teacher, "Biology 10A", "Biology")


@pytest.fixture(name="assignment")
def fixture_assignment(classroom):
    """An open assignment in `classroom`."""
    return Assignment.objects.create(
        classroom=classroom, title="Cells", due_date=timezone.now() + timedelta(days=1)
    )


@pytest.fixture(name="attachment")
def fixture_attachment(teacher, assignment):
    """A PDF attached to `assignment`."""
    return services.add_attachment(
        teacher, assignment.pk, SimpleUploadedFile("lecture.pdf", PDF)
    )


@pytest.fixture(name="enrolled_api")
def fixture_enrolled_api(student, classroom):
    """API client of a student who has joined `classroom`."""
    join_class(student, classroom.code)
    return logged_in_client(student)


def attachments_url(assignment):
    """URL for attaching a file to an assignment."""
    return f"/api/assignments/{assignment.pk}/attachments/"


def attachment_url(attachment):
    """URL of one attachment."""
    return f"/api/assignments/{attachment.assignment_id}/attachments/{attachment.pk}/"


def upload(client, assignment, name="lecture.pdf", content=PDF):
    """POST a file as the browser does (multipart/form-data); returns the response."""
    return client.post(
        attachments_url(assignment),
        {"file": SimpleUploadedFile(name, content)},
        format="multipart",
    )


def stored_files(media):
    """Every file on disk under the media folder."""
    return [path for path in Path(media).rglob("*") if path.is_file()]


# --- Upload ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name, content", [("lecture.pdf", PDF), ("Эс.PNG", PNG), ("bom.pdf", b"\xef\xbb\xbf" + PDF)]
)
def test_teacher_attaches_pdf_or_png(teacher_api, assignment, media, name, content):
    response = upload(teacher_api, assignment, name, content)

    assert response.status_code == 201
    data = response.json()
    assert set(data) == {"id", "name", "size", "created_at"}
    assert (data["name"], data["size"]) == (name, len(content))
    assert [path.read_bytes() for path in stored_files(media)] == [content]


def test_files_with_the_same_name_are_kept_apart(teacher_api, assignment, media):
    upload(teacher_api, assignment)
    upload(teacher_api, assignment)

    attachments = teacher_api.get(f"/api/assignments/{assignment.pk}/").json()["attachments"]

    assert [item["name"] for item in attachments] == ["lecture.pdf", "lecture.pdf"]
    assert len(stored_files(media)) == 2


@pytest.mark.parametrize(
    "name, content",
    [
        ("notes.txt", b"hello"),
        ("photo.jpg", b"\xff\xd8\xff\xe0"),
        ("no_extension", PDF),
        ("virus.pdf", b"MZ\x90\x00"),  # an .exe renamed to .pdf
        ("page.png", b"<script>alert(1)</script>"),
        ("really_a_pdf.png", PDF),
    ],
)
def test_other_files_are_rejected(teacher_api, assignment, media, name, content):
    response = upload(teacher_api, assignment, name, content)

    assert response.status_code == 400
    assert response.json() == {"file": [TYPE_MESSAGE]}
    assert not Attachment.objects.exists()
    assert not stored_files(media)


def test_empty_file_is_rejected(teacher_api, assignment):
    response = upload(teacher_api, assignment, content=b"")

    assert response.status_code == 400
    assert response.json() == {"file": ["Файл хоосон байна."]}


def test_file_size_limit(teacher_api, assignment, monkeypatch):
    monkeypatch.setattr(serializers, "MAX_FILE_SIZE_MB", 1)
    limit = 1024 * 1024

    exact = upload(teacher_api, assignment, content=PDF.ljust(limit))
    too_big = upload(teacher_api, assignment, content=PDF.ljust(limit + 1))

    assert exact.status_code == 201
    assert too_big.status_code == 400
    assert too_big.json() == {"file": ["Файлын хэмжээ 1 MB-аас их байж болохгүй."]}


def test_request_without_a_file_is_rejected(teacher_api, assignment):
    for body, body_format in (({}, "multipart"), ({"file": "lecture.pdf"}, "json")):
        response = teacher_api.post(attachments_url(assignment), body, format=body_format)

        assert response.status_code == 400
        assert response.json() == {"file": ["Файл сонгоно уу."]}


def test_only_the_classs_teacher_can_attach(other_teacher, enrolled_api, assignment):
    assert upload(logged_in_client(other_teacher), assignment).status_code == 404
    assert upload(enrolled_api, assignment).status_code == 403
    assert upload(APIClient(), assignment).status_code == 401
    assert not Attachment.objects.exists()


# --- Listing and download ------------------------------------------------------------------


def test_enrolled_student_sees_and_downloads_attachment(enrolled_api, assignment, attachment):
    listed = enrolled_api.get(f"/api/assignments/{assignment.pk}/").json()["attachments"]
    response = enrolled_api.get(attachment_url(attachment))

    assert [(item["id"], item["name"]) for item in listed] == [(attachment.pk, "lecture.pdf")]
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == PDF
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"] == 'attachment; filename="lecture.pdf"'
    assert response["X-Content-Type-Options"] == "nosniff"


def test_users_outside_the_class_cannot_download(other_teacher, student_api, attachment):
    url = attachment_url(attachment)

    assert student_api.get(url).status_code == 404  # has not joined
    assert logged_in_client(other_teacher).get(url).status_code == 404
    assert APIClient().get(url).status_code == 401


def test_removed_student_can_no_longer_download(student, enrolled_api, classroom, attachment):
    url = attachment_url(attachment)
    assert enrolled_api.get(url).status_code == 200

    remove_student(classroom.teacher, classroom.pk, student.pk)

    assert enrolled_api.get(url).status_code == 404


def test_attachment_is_not_reachable_through_another_assignment(
    teacher_api, classroom, attachment
):
    other = Assignment.objects.create(
        classroom=classroom, title="Other", due_date=timezone.now() + timedelta(days=1)
    )
    url = f"{attachments_url(other)}{attachment.pk}/"

    for response in (teacher_api.get(url), teacher_api.delete(url)):
        assert response.status_code == 404
        assert response.json() == {"detail": "Хавсралт олдсонгүй."}
    assert Attachment.objects.filter(pk=attachment.pk).exists()


def test_download_is_404_when_the_stored_file_is_missing(teacher_api, attachment, media):
    for path in stored_files(media):
        path.unlink()

    response = teacher_api.get(attachment_url(attachment))

    assert response.status_code == 404
    assert response.json() == {"detail": "Хавсралт олдсонгүй."}


# --- Delete --------------------------------------------------------------------------------


def test_teacher_deletes_attachment_and_its_file(
    teacher_api, attachment, media, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = teacher_api.delete(attachment_url(attachment))

    assert response.status_code == 204
    assert not Attachment.objects.exists()
    assert not stored_files(media)


def test_deleting_the_class_deletes_the_files(
    classroom, attachment, media, django_capture_on_commit_callbacks
):
    assert attachment.pk and stored_files(media)

    with django_capture_on_commit_callbacks(execute=True):
        classroom.delete()

    assert not Attachment.objects.exists()
    assert not stored_files(media)


def test_others_cannot_delete_attachment(other_teacher, enrolled_api, attachment, media):
    assert logged_in_client(other_teacher).delete(attachment_url(attachment)).status_code == 404
    assert enrolled_api.delete(attachment_url(attachment)).status_code == 403
    assert Attachment.objects.exists()
    assert stored_files(media)
