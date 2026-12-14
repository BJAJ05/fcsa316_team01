"""US-11 endpoint tests, with the internal AI transport mocked."""

import json
from unittest.mock import patch

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from assignments.models import Question
from assignments.tests import (  # pylint: disable=unused-import
    MULTIPLE_CHOICE,
    fixture_assignment,
    fixture_classroom,
)
from conftest import logged_in_client
from grading.models import Submission

pytestmark = pytest.mark.django_db

OPTIONS = {"topic": "Тэгшитгэл", "kind": "fill_in", "difficulty": "medium", "count": 1}
FILL_IN = {"kind": "fill_in", "text": "2 + 2 = ?", "points": 1, "correct_answer": "4"}


@pytest.fixture(autouse=True)
def clear_throttle():
    """Keep the per-user throttle isolated across tests."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(name="provider")
def fixture_provider():
    """Replace the upstream transport."""
    with patch("learning_ai.client.generate") as generate:
        generate.return_value = json.dumps({"questions": [FILL_IN]})
        yield generate


def _url(assignment):
    return f"/api/assignments/{assignment.pk}/generate-questions/"


@pytest.mark.parametrize("draft", [FILL_IN, MULTIPLE_CHOICE])
def test_drafts_follow_existing_validation_and_save_is_explicit(
    teacher_api, assignment, provider, draft
):
    provider.return_value = json.dumps({"questions": [draft]})
    response = teacher_api.post(_url(assignment), {**OPTIONS, "kind": draft["kind"]}, format="json")
    assert response.status_code == 200
    assert not Question.objects.filter(assignment=assignment).exists()
    purpose, prompt, output_format = provider.call_args.args
    assert (purpose, output_format) == ("question_variations", "json")
    assert OPTIONS["topic"] in prompt
    assert assignment.instructions not in prompt
    reviewed = response.data["questions"][0]
    reviewed["text"] = "Багшийн хянасан асуулт"
    response = teacher_api.post(
        f"/api/assignments/{assignment.pk}/questions/", reviewed, format="json"
    )
    assert response.status_code == 201
    assert Question.objects.get(assignment=assignment).text == reviewed["text"]


def test_generation_checks_role_ownership_and_lock(
    assignment, teacher_api, student, other_teacher, provider
):
    url = _url(assignment)
    assert APIClient().post(url, OPTIONS, format="json").status_code == 401
    assert logged_in_client(student).post(url, OPTIONS, format="json").status_code == 403
    assert logged_in_client(other_teacher).post(url, OPTIONS, format="json").status_code == 404
    Submission.objects.create(assignment=assignment, student=student, score=0, max_score=1)
    assert teacher_api.post(url, OPTIONS, format="json").status_code == 400
    provider.assert_not_called()


@pytest.mark.parametrize("changes", [
    {"topic": " "}, {"topic": "a" * 201}, {"difficulty": "other"}, {"kind": "essay"},
    {"count": 0}, {"count": 4},
])
def test_invalid_generation_options(teacher_api, assignment, provider, changes):
    response = teacher_api.post(_url(assignment), {**OPTIONS, **changes}, format="json")
    assert response.status_code == 400
    provider.assert_not_called()


@pytest.mark.parametrize("output", [
    "not JSON",
    json.dumps({"questions": []}),
    json.dumps({"questions": [MULTIPLE_CHOICE]}),
    json.dumps({"questions": [{**FILL_IN, "correct_answer": ""}]}),
    json.dumps({"questions": [{**FILL_IN, "points": 101}]}),
])
def test_invalid_generated_drafts_are_rejected(teacher_api, assignment, provider, output):
    provider.return_value = output
    response = teacher_api.post(_url(assignment), OPTIONS, format="json")
    assert response.status_code == 502
    assert not Question.objects.filter(assignment=assignment).exists()


def test_disabled_ai_does_not_disable_assignment_editing(teacher_api, assignment, settings):
    settings.LLM_ENABLED = False
    with patch("learning_ai.client.httpx.stream") as mocked:
        assert teacher_api.post(_url(assignment), OPTIONS, format="json").status_code == 503
    mocked.assert_not_called()
    response = teacher_api.post(
        f"/api/assignments/{assignment.pk}/questions/", FILL_IN, format="json"
    )
    assert response.status_code == 201
