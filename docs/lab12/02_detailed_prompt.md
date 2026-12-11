# 2. Тодорхой, дэлгэрэнгүй prompt

**AI хэрэгсэл:** Claude (Claude Code), 2026.12.11
**Контекст:** AI-д `backend/grading/` (models, scoring, services, serializers, views, tests),
`backend/assignments/serializers.py`, `backend/conftest.py` файлуудыг уншуулсан.

## Prompt

```text
Төсөл: Django 5.2 + DRF backend (LMS). Давхаргатай бүтэцтэй: views.py (эрх, serializer) →
services.py (бизнес логик, өөрийн exception) → models.py. Pylint (max 100 мөр), pytest.

Даалгавар: US-08 "Алдаатай асуултуудыг дахин давтах".
Given сурагч дасгалын үр дүнгийн хуудсанд байх үед, When "Алдаагаа засах" товч дарахад,
Then систем зөвхөн буруу хариулсан асуултуудыг ялган харуулж, дахин ажиллах боломж олгоно.

backend/grading/services.py-д 2 функц нэм:
1. list_mistakes(student, submission_id): тухайн сурагчийн илгээлтийн буруу (хариулаагүйг
   оруулаад) асуултуудыг асуултын дарааллаар, сонголтуудтай нь буцаана.
2. retry_mistakes(student, submission_id, answers): зөвхөн буруу асуултуудад өгсөн шинэ
   хариултыг дүгнэнэ. answers нь SubmissionInputSerializer-ийнхтэй ижил хэлбэр:
   [{"question": id, "choice": id|None, "text": str}].

Шаардлага:
- scoring.grade(), build_answer_keys()-ийг дахин ашигла. Шинэ дүгнэх логик бичихгүй.
- Хадгалсан Submission-ий оноог БҮҮ өөрчил (US-07: нэг оролдлого, багшийн тайлан).
  Retry нь зөвхөн дадлага. Шинэ model, migration нэмэхгүй.
- Зөвхөн өөрийн илгээлт: бусдынх бол SubmissionNotFound (API 404).
- Буруу биш асуулт эсвэл өөр даалгаврын асуулт ирвэл InvalidAnswer.
- Буруу асуулт байхгүй бол NoMistakes exception.
- Зөв хариултыг (correct_answer, is_correct сонголт) хэзээ ч буцаахгүй.
- API: GET /api/submissions/<id>/mistakes/, POST /api/submissions/<id>/retry/,
  зөвхөн IsStudent. Алдааны мессеж монголоор.
- pytest тест: service болон API тест, одоо байгаа conftest fixture-уудыг ашигла.
```

## AI-ийн анхны хариу (засваргүй)

`backend/grading/services.py`-д нэмэх:

```python
class NoMistakes(Exception):
    """Every question of the submission was answered correctly: nothing to retry."""


def _wrong_question_ids(submission):
    """Ids of the questions the student got wrong (or did not answer) in the submission."""
    return set(
        Answer.objects.filter(submission=submission, is_correct=False).values_list(
            "question_id", flat=True
        )
    )


def list_mistakes(student, submission_id):
    """The questions the student got wrong, in order, with their options (US-08)."""
    submission = get_submission(student, submission_id)
    return Question.objects.filter(
        pk__in=_wrong_question_ids(submission)
    ).prefetch_related("choices")


def retry_mistakes(student, submission_id, answers):
    """
    Grade new answers to the questions the student got wrong (US-08). Practice only: the
    saved Submission and its score do not change. Returns a scoring.GradeResult.
    """
    submission = get_submission(student, submission_id)
    wrong_ids = _wrong_question_ids(submission)
    if not wrong_ids:
        raise NoMistakes(submission_id)
    keys = [
        key for key in build_answer_keys(submission.assignment) if key.question_id in wrong_ids
    ]
    keys_by_question = {key.question_id: key for key in keys}
    given = {}
    for answer in answers:
        key = keys_by_question.get(answer["question"])
        if key is None:
            raise InvalidAnswer(answer["question"])
        if key.kind == Question.Kind.MULTIPLE_CHOICE:
            given[key.question_id] = answer.get("choice")
        else:
            given[key.question_id] = answer.get("text", "")
    return grade(keys, given)
```

`backend/grading/serializers.py`-д нэмэх:

```python
class RetryInputSerializer(serializers.Serializer):  # pylint: disable=abstract-method
    """New answers to the questions the student got wrong (US-08)."""

    answers = AnswerInputSerializer(many=True)
```

`backend/grading/views.py`-д нэмэх:

```python
class MistakesView(APIView):
    """GET /api/submissions/<id>/mistakes/ → the questions the student got wrong."""

    permission_classes = [IsStudent]

    def get(self, request, submission_id):
        try:
            questions = services.list_mistakes(request.user, submission_id)
        except services.SubmissionNotFound as exc:
            raise NotFound(SUBMISSION_NOT_FOUND_MESSAGE) from exc
        return Response(StudentQuestionSerializer(questions, many=True).data)


class RetryView(APIView):
    """POST /api/submissions/<id>/retry/ {answers} → grade the retried questions."""

    permission_classes = [IsStudent]

    def post(self, request, submission_id):
        serializer = RetryInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = services.retry_mistakes(
                request.user, submission_id, serializer.validated_data["answers"]
            )
        except services.SubmissionNotFound as exc:
            raise NotFound(SUBMISSION_NOT_FOUND_MESSAGE) from exc
        except services.NoMistakes as exc:
            raise ValidationError({"non_field_errors": [NO_MISTAKES_MESSAGE]}) from exc
        except services.InvalidAnswer as exc:
            raise ValidationError({"answers": [INVALID_ANSWER_MESSAGE]}) from exc
        return Response(
            {
                "score": result.score,
                "max_score": result.max_score,
                "results": [
                    {"question": r.question_id, "is_correct": r.is_correct,
                     "points_awarded": r.points_awarded, "points": r.points}
                    for r in result.results
                ],
            }
        )
```

`backend/grading/urls.py`:

```python
path("<int:submission_id>/mistakes/", views.MistakesView.as_view(), name="submission-mistakes"),
path("<int:submission_id>/retry/", views.RetryView.as_view(), name="submission-retry"),
```

Тест (хэсэг):

```python
def test_retry_grades_only_the_mistakes_and_keeps_the_score(student, assignment, questions):
    multiple_choice, fill_in = questions
    submission = services.submit_assignment(
        student, assignment.pk, [{"question": fill_in.pk, "choice": None, "text": "Улаанбаатар"}]
    )

    result = services.retry_mistakes(
        student, submission.pk,
        [{"question": multiple_choice.pk, "choice": choice(multiple_choice, "4").pk, "text": ""}],
    )

    assert (result.score, result.max_score) == (2, 2)
    submission.refresh_from_db()
    assert submission.score == 3
```
