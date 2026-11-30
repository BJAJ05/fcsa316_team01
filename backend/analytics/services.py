"""
Business layer for `analytics` (AnalyticsService in the architecture diagram).

Student progress and teacher class reports (reads data from the other apps).
Put the rules of US-12, US-13 here as plain functions so they can be unit tested
without HTTP. Views call these functions; these functions use the models.
"""

from collections import defaultdict
from dataclasses import dataclass

from django.db.models import (
    Avg,
    Case,
    Count,
    F,
    FloatField,
    Q,
    Value,
    When,
)
from django.db.models.expressions import ExpressionWrapper
from django.utils import timezone

from assignments.models import Assignment
from classrooms.services import get_taught_class, list_classes
from grading.models import Answer, Submission

# How many "most missed" questions the class report lists (US-13).
HARDEST_QUESTION_LIMIT = 5


def _completion_percent(submitted, expected):
    return round(submitted * 100 / expected) if expected else 0


def student_progress(student):
    """Return assignment completion and average scores for each class the student joined."""
    classrooms = list(list_classes(student))
    if not classrooms:
        return []

    classroom_ids = [classroom.pk for classroom in classrooms]
    stats = (
        Assignment.objects.filter(classroom_id__in=classroom_ids)
        .values("classroom_id")
        .annotate(
            assignment_count=Count("pk", distinct=True),
            submitted_count=Count(
                "submissions__pk",
                filter=Q(submissions__student=student),
                distinct=True,
            ),
            average_percent=Avg(
                Case(
                    When(submissions__max_score=0, then=Value(0.0)),
                    default=ExpressionWrapper(
                        F("submissions__score") * Value(100.0)
                        / F("submissions__max_score"),
                        output_field=FloatField(),
                    ),
                    output_field=FloatField(),
                ),
                filter=Q(submissions__student=student),
            ),
        )
    )
    stats_by_class = {row["classroom_id"]: row for row in stats}

    # The student's percentage per assignment (at most one submission each).
    percent_by_assignment = {
        submission.assignment.pk: submission.percent
        for submission in Submission.objects.filter(
            student=student, assignment__classroom__in=classroom_ids
        ).select_related("assignment")
    }
    # .values() gives plain dicts: the editor's type checker knows their keys, whereas
    # attributes Django adds at runtime (classroom_id, Prefetch to_attr) look unknown to it.
    assignments_by_class = {classroom_id: [] for classroom_id in classroom_ids}
    for row in (
        Assignment.objects.filter(classroom__in=classroom_ids)
        .order_by("due_date", "pk")
        .values("pk", "classroom", "title", "due_date")
    ):
        assignments_by_class[row["classroom"]].append(
            {
                "id": row["pk"],
                "title": row["title"],
                # In the project's time zone (+08:00), like every other API's dates.
                "due_date": timezone.localtime(row["due_date"]),
                "percent": percent_by_assignment.get(row["pk"]),
            }
        )

    progress = []
    for classroom in classrooms:
        class_stats = stats_by_class.get(classroom.pk, {})
        assignment_count = class_stats.get("assignment_count", 0)
        submitted_count = class_stats.get("submitted_count", 0)
        average_percent = class_stats.get("average_percent")
        progress.append(
            {
                "class_id": classroom.pk,
                "class_name": classroom.name,
                "subject": classroom.subject,
                "assignment_count": assignment_count,
                "submitted_count": submitted_count,
                "completion_percent": _completion_percent(submitted_count, assignment_count),
                "average_percent": (
                    round(average_percent) if average_percent is not None else None
                ),
                "assignments": assignments_by_class[classroom.pk],
            }
        )
    return progress


@dataclass
class _SubmissionTotals:
    """Accumulate submission counts and normalized scores for one report row."""

    count: int = 0
    percent_sum: float = 0.0

    def add(self, percent):
        """Include a single submission."""
        self.count += 1
        self.percent_sum += percent

    def summarize(self, expected):
        """Calculate the report metrics using the number of expected submissions."""
        return {
            "submitted_count": self.count,
            "missing_count": expected - self.count,
            "completion_percent": _completion_percent(self.count, expected),
            "average_percent": round(self.percent_sum / self.count) if self.count else None,
        }


_SCORE_BANDS = ((0, 19), (20, 39), (40, 59), (60, 79), (80, 100))


def _hardest_questions(classroom, student_ids):
    """
    The questions the class's current students got wrong most often (US-13): the highest share
    of wrong answers first, ties by the number of wrong answers; questions nobody missed are
    left out. US-07 saves an Answer for every question of a submission (unanswered = wrong).
    """
    rows = (
        Answer.objects.filter(
            submission__assignment__classroom=classroom,
            submission__student__in=student_ids,
        )
        .values("question", "question__text", "question__assignment__title")
        .annotate(
            answer_count=Count("pk"),
            wrong_count=Count("pk", filter=Q(is_correct=False)),
        )
        .filter(wrong_count__gt=0)
    )
    # Sorted on the exact share, not the rounded percentage, so rounding creates no false ties.
    ranked = sorted(
        rows,
        key=lambda row: (
            -row["wrong_count"] / row["answer_count"],
            -row["wrong_count"],
            row["question"],
        ),
    )
    return [
        {
            "question_id": row["question"],
            "assignment_title": row["question__assignment__title"],
            "text": row["question__text"],
            "answer_count": row["answer_count"],
            "wrong_count": row["wrong_count"],
            "wrong_percent": round(row["wrong_count"] * 100 / row["answer_count"]),
        }
        for row in ranked[:HARDEST_QUESTION_LIMIT]
    ]


def teacher_class_report(teacher, class_id):
    """Summarize the class and its current roster, using normalized submission scores."""
    classroom = get_taught_class(teacher, class_id)
    students = list(classroom.students.order_by("email").values("id", "email"))
    # Queried through the model: the editor does not know reverse relations (classroom.assignments).
    assignments = list(Assignment.objects.filter(classroom=classroom).values("id", "title"))
    totals = _SubmissionTotals()
    by_assignment = defaultdict(_SubmissionTotals)
    by_student = defaultdict(_SubmissionTotals)
    band_counts = [0] * len(_SCORE_BANDS)

    for assignment_id, student_id, score, max_score in (
        Submission.objects.filter(
            assignment_id__in=[assignment["id"] for assignment in assignments],
            student_id__in=[student["id"] for student in students],
        )
        .values_list("assignment_id", "student_id", "score", "max_score")
        .iterator()
    ):
        percent = score * 100 / max_score if max_score else 0
        totals.add(percent)
        by_assignment[assignment_id].add(percent)
        by_student[student_id].add(percent)
        # Bucket by whole percentage, like the score shown in US12. Keep 100% in the last band.
        band_counts[min(round(percent) // 20, len(band_counts) - 1)] += 1

    expected = len(students) * len(assignments)
    return {
        "class_id": classroom.pk,
        "class_name": classroom.name,
        "subject": classroom.subject,
        "student_count": len(students),
        "assignment_count": len(assignments),
        "expected_count": expected,
        **totals.summarize(expected),
        "score_distribution": [
            {"min_percent": lower, "max_percent": upper, "count": count}
            for (lower, upper), count in zip(_SCORE_BANDS, band_counts)
        ],
        "assignments": [
            {**assignment, **by_assignment[assignment["id"]].summarize(len(students))}
            for assignment in assignments
        ],
        "students": [
            {**student, **by_student[student["id"]].summarize(len(assignments))}
            for student in students
        ],
        "hardest_questions": _hardest_questions(
            classroom, [student["id"] for student in students]
        ),
    }
