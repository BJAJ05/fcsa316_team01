"""Tests for `analytics`. Run with `pytest` from the backend folder."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from analytics.services import student_progress, teacher_class_report
from assignments.models import Assignment
from classrooms.services import create_class, join_class, remove_student
from conftest import logged_in_client, make_user
from grading.models import Submission

pytestmark = pytest.mark.django_db


def make_assignment(classroom, title):
    """Create an assignment due tomorrow."""
    return Assignment.objects.create(
        classroom=classroom,
        title=title,
        due_date=timezone.now() + timedelta(days=1),
    )


def test_student_progress_for_classes_without_assignments_is_empty(student):
    assert not student_progress(student)


def test_student_progress_aggregates_only_the_students_submissions(teacher, student):
    classroom = create_class(teacher, "Биологи 10А", "Биологи")
    join_class(student, classroom.code)
    assignments = [make_assignment(classroom, f"Даалгавар {index}") for index in range(4)]
    Submission.objects.create(
        assignment=assignments[0], student=student, score=8, max_score=10
    )
    Submission.objects.create(
        assignment=assignments[1], student=student, score=7, max_score=10
    )
    classmate = make_user("classmate@example.com", User.Role.STUDENT)
    Submission.objects.create(
        assignment=assignments[2], student=classmate, score=10, max_score=10
    )

    result = student_progress(student)

    assert result == [
        {
            "class_id": classroom.pk,
            "class_name": "Биологи 10А",
            "subject": "Биологи",
            "assignment_count": 4,
            "submitted_count": 2,
            "completion_percent": 50,
            "average_percent": 75,
            "assignments": [
                {
                    "id": assignment.pk,
                    "title": assignment.title,
                    "due_date": assignment.due_date,
                    "percent": percent,
                }
                for assignment, percent in zip(assignments, [80, 70, None, None])
            ],
        }
    ]


def test_student_progress_without_submissions_has_zero_completion_and_null_average(
    teacher, student
):
    classroom = create_class(teacher, "Математик", "Математик")
    join_class(student, classroom.code)
    assignment = make_assignment(classroom, "Тэгшитгэл")

    result = student_progress(student)

    assert result[0]["completion_percent"] == 0
    assert result[0]["average_percent"] is None
    assert result[0]["assignments"][0]["percent"] is None
    assert result[0]["assignments"][0]["id"] == assignment.pk


def test_student_progress_for_enrolled_class_without_assignments(teacher, student):
    classroom = create_class(teacher, "Физик", "Физик")
    join_class(student, classroom.code)

    result = student_progress(student)

    assert result[0]["assignment_count"] == 0
    assert result[0]["submitted_count"] == 0
    assert result[0]["completion_percent"] == 0
    assert result[0]["average_percent"] is None
    assert result[0]["assignments"] == []


def test_student_progress_excludes_classes_the_student_did_not_join(teacher, student):
    classroom = create_class(teacher, "Биологи", "Биологи")
    make_assignment(classroom, "Эс")

    assert not student_progress(student)


def test_student_progress_endpoint_is_student_only(teacher, student):
    response = logged_in_client(student).get("/api/analytics/progress/")
    assert response.status_code == 200
    assert response.data == []

    teacher_response = logged_in_client(teacher).get("/api/analytics/progress/")
    assert teacher_response.status_code == 403

    assert APIClient().get("/api/analytics/progress/").status_code == 401


def test_student_progress_endpoint_returns_the_class_and_its_assignments(teacher, student):
    classroom = create_class(teacher, "Биологи 10А", "Биологи")
    join_class(student, classroom.code)
    graded = make_assignment(classroom, "Эс")
    make_assignment(classroom, "Генетик")
    Submission.objects.create(assignment=graded, student=student, score=8, max_score=10)

    response = logged_in_client(student).get("/api/analytics/progress/")

    assert response.status_code == 200
    [progress] = response.json()
    assert (progress["class_name"], progress["completion_percent"]) == ("Биологи 10А", 50)
    assert progress["average_percent"] == 80
    assert [(a["title"], a["percent"]) for a in progress["assignments"]] == [
        ("Эс", 80),
        ("Генетик", None),
    ]
    # Dates come in the project's time zone, like the other APIs.
    assert progress["assignments"][0]["due_date"].endswith("+08:00")


def test_teacher_class_report_counts_only_current_roster_and_class(teacher, student):
    classroom = create_class(teacher, "Биологи 10А", "Биологи")
    classmate = make_user("classmate@example.com", User.Role.STUDENT)
    former_student = make_user("former@example.com", User.Role.STUDENT)
    for member in (student, classmate, former_student):
        join_class(member, classroom.code)

    first = make_assignment(classroom, "Эс")
    second = make_assignment(classroom, "Генетик")
    other_class = create_class(teacher, "Биологи 10Б", "Биологи")
    join_class(student, other_class.code)
    other_assignment = make_assignment(other_class, "Экологи")
    for assignment, member, score, max_score in [
        (first, student, 1, 5),
        (second, student, 10, 10),
        (first, former_student, 9, 10),
        (other_assignment, student, 8, 10),
    ]:
        Submission.objects.create(
            assignment=assignment, student=member, score=score, max_score=max_score
        )
    remove_student(teacher, classroom.pk, former_student.pk)

    response = logged_in_client(teacher).get(f"/api/analytics/classes/{classroom.pk}/report/")

    assert response.status_code == 200
    report = response.json()
    assert report["class_id"] == classroom.pk
    assert report["class_name"] == classroom.name
    assert report["subject"] == classroom.subject
    assert report["student_count"] == 2
    assert report["assignment_count"] == 2
    assert report["expected_count"] == 4
    assert report["submitted_count"] == 2
    assert report["missing_count"] == 2
    assert report["completion_percent"] == 50
    assert report["average_percent"] == 60
    assert report["assignments"] == [
        {
            "id": assignment.pk,
            "title": assignment.title,
            "submitted_count": 1,
            "missing_count": 1,
            "completion_percent": 50,
            "average_percent": percent,
        }
        for assignment, percent in [(first, 20), (second, 100)]
    ]
    assert report["students"] == [
        {
            "id": classmate.pk,
            "email": classmate.email,
            "submitted_count": 0,
            "missing_count": 2,
            "completion_percent": 0,
            "average_percent": None,
        },
        {
            "id": student.pk,
            "email": student.email,
            "submitted_count": 2,
            "missing_count": 0,
            "completion_percent": 100,
            "average_percent": 60,
        },
    ]
    assert report["score_distribution"] == [
        {"min_percent": 0, "max_percent": 19, "count": 0},
        {"min_percent": 20, "max_percent": 39, "count": 1},
        {"min_percent": 40, "max_percent": 59, "count": 0},
        {"min_percent": 60, "max_percent": 79, "count": 0},
        {"min_percent": 80, "max_percent": 100, "count": 1},
    ]


@pytest.mark.parametrize(
    ("enrolled", "has_assignment"), [(False, True), (True, False), (True, True)]
)
def test_teacher_class_report_without_submissions(teacher, student, enrolled, has_assignment):
    classroom = create_class(teacher, "Хими", "Хими")
    if enrolled:
        join_class(student, classroom.code)
    if has_assignment:
        make_assignment(classroom, "Уусмал")

    report = teacher_class_report(teacher, classroom.pk)

    assert len(report["students"]) == int(enrolled)
    assert len(report["assignments"]) == int(has_assignment)
    assert report["expected_count"] == int(enrolled and has_assignment)
    assert report["missing_count"] == report["expected_count"]
    for row in [report, *report["students"], *report["assignments"]]:
        assert row["submitted_count"] == row["completion_percent"] == 0
        assert row["average_percent"] is None
    assert all(band["count"] == 0 for band in report["score_distribution"])


def test_teacher_class_report_counts_zero_max_score_as_submitted(teacher, student):
    classroom = create_class(teacher, "Математик", "Математик")
    join_class(student, classroom.code)
    assignment = make_assignment(classroom, "Тэгшитгэл")
    Submission.objects.create(assignment=assignment, student=student, score=0, max_score=0)

    report = teacher_class_report(teacher, classroom.pk)

    assert report["completion_percent"] == 100
    assert report["average_percent"] == 0
    assert report["score_distribution"][0]["count"] == 1


def test_teacher_class_report_is_private_to_owner(teacher, other_teacher, student):
    classroom = create_class(teacher, "Математик", "Математик")
    join_class(student, classroom.code)
    url = f"/api/analytics/classes/{classroom.pk}/report/"

    assert APIClient().get(url).status_code == 401
    assert logged_in_client(student).get(url).status_code == 403
    assert logged_in_client(other_teacher).get(url).status_code == 404
    assert logged_in_client(teacher).get("/api/analytics/classes/0/report/").status_code == 404
