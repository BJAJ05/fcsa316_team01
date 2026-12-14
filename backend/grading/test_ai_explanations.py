"""US-10 endpoint tests. The provider is always mocked."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from conftest import logged_in_client, make_user
from grading.conftest import choice
from grading.models import Submission
from grading.tests import submit
from learning_ai.client import GenerationFailed

pytestmark = pytest.mark.django_db


@pytest.fixture(name="config", autouse=True)
def fixture_config(settings):
    """Isolate the per-user throttle and never contact a real provider."""
    cache.clear()
    settings.LLM_ENABLED = True
    settings.LLM_ENDPOINT_URL = "http://llm-endpoint:8080/generate"
    with patch("learning_ai.client.generate") as provider:
        provider.return_value = "Тайлбар"
        yield provider
    cache.clear()


@pytest.fixture(name="graded")
def fixture_graded(student_api, assignment, questions):
    """Submit two wrong answers through the normal grading endpoint."""
    multiple_choice, fill_in = questions
    response = submit(student_api, assignment, [
        {"question": multiple_choice.pk, "choice": choice(multiple_choice, "3").pk},
        {"question": fill_in.pk, "text": "private@example.com secret-password"},
    ])
    assert response.status_code == 201
    return response.data["id"]


def _url(submission_id, question_id):
    return f"/api/submissions/{submission_id}/questions/{question_id}/explain/"


def _set_due_date(assignment, days):
    assignment.due_date = timezone.now() + timedelta(days=days)
    assignment.save(update_fields=["due_date"])


def test_open_assignment_uses_only_fixed_guidance(student_api, graded, questions, config):
    for question in questions:
        response = student_api.post(_url(graded, question.pk))
        assert response.status_code == 200
        if question.correct_answer:
            assert question.correct_answer not in response.data["explanation"]
        assert '"4"' not in response.data["explanation"]
    config.assert_not_called()


def test_closed_assignment_minimizes_context(
    student_api, assignment, graded, questions, config
):
    _set_due_date(assignment, -1)
    multiple_choice, fill_in = questions
    response = student_api.post(_url(graded, fill_in.pk), {"prompt": "client override"})
    assert response.status_code == 200
    assert response.data == {"explanation": "Тайлбар"}
    purpose, prompt, output_format = config.call_args.args
    assert (purpose, output_format) == ("explanation", "text")
    assert fill_in.correct_answer in prompt
    for private_value in (
        "student@example.com", "private@example.com", "secret-password", assignment.title,
        "client override", multiple_choice.text,
    ):
        assert private_value not in prompt

    response = student_api.post(_url(graded, multiple_choice.pk))
    assert response.status_code == 200
    prompt = config.call_args.args[1]
    assert '"оролдлого": "3"' in prompt
    assert '"зөв хариулт": "4"' in prompt


def test_only_owner_can_explain_an_answer(graded, questions, teacher_api, student_api, config):
    other = make_user("other@example.com", User.Role.STUDENT)
    url = _url(graded, questions[0].pk)
    assert APIClient().post(url).status_code == 401
    assert teacher_api.post(url).status_code == 403
    assert logged_in_client(other).post(url).status_code == 404
    assert student_api.post(_url(graded, 0)).status_code == 404
    config.assert_not_called()


def test_correct_answer_is_rejected_and_omitted_answer_is_eligible(
    student_api, assignment, questions, config
):
    correct, omitted = questions
    result = submit(student_api, assignment, [
        {"question": correct.pk, "choice": choice(correct, "4").pk},
    ])
    assert student_api.post(_url(result.data["id"], correct.pk)).status_code == 400
    _set_due_date(assignment, -1)
    assert student_api.post(_url(result.data["id"], omitted.pk)).status_code == 200
    assert "Хариулаагүй" in config.call_args.args[1]


def test_ai_failure_does_not_change_grading(student_api, assignment, graded, questions, config):
    _set_due_date(assignment, -1)
    config.side_effect = GenerationFailed(429, 15)
    submission = Submission.objects.get(pk=graded)
    answers_before = list(submission.answers.values())
    response = student_api.post(_url(graded, questions[0].pk))
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "15"
    score = submission.score
    submission.refresh_from_db()
    assert submission.score == score
    assert list(submission.answers.values()) == answers_before
    assert student_api.get(f"/api/submissions/{graded}/").status_code == 200


def test_reopened_assignment_returns_fixed_guidance(
    student_api, assignment, graded, questions, config
):
    _set_due_date(assignment, -1)

    def reopen(*_):
        _set_due_date(assignment, 1)
        return "Restricted answer"

    config.side_effect = reopen
    response = student_api.post(_url(graded, questions[0].pk))
    assert response.status_code == 200
    assert "Restricted answer" not in response.data["explanation"]


def test_ai_action_is_throttled_per_user(student_api, graded, questions):
    url = _url(graded, questions[0].pk)
    for _ in range(3):
        assert student_api.post(url).status_code == 200
    assert student_api.post(url).status_code == 429
