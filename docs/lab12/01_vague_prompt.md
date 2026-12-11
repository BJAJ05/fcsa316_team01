# 1. Ерөнхий, тодорхойгүй prompt

**AI хэрэгсэл:** Claude (Claude Code), 2026.12.11
**Контекст:** Ямар ч файл, төслийн тайлбар өгөөгүй. Зөвхөн доорх нэг өгүүлбэр.

## Prompt

```text
Сурагчийн буруу хариулсан асуултуудыг дахин шалгадаг функц бичээд өг.
```

## AI-ийн анхны хариу (засваргүй)

> Мэдээж! Сурагчийн буруу хариултуудыг дахин шалгах энгийн Python функц:

```python
def recheck_wrong_answers(questions, student_answers, new_answers):
    """
    questions: [{"id": 1, "text": "...", "correct": "B"}, ...]
    student_answers: {1: "A", 2: "C"}  # анхны хариултууд
    new_answers: {1: "B"}              # дахин өгсөн хариултууд
    """
    wrong = [q for q in questions if student_answers.get(q["id"]) != q["correct"]]

    results = []
    score = 0
    for q in wrong:
        answer = new_answers.get(q["id"])
        is_correct = answer == q["correct"]
        if is_correct:
            score += 1
            student_answers[q["id"]] = answer  # хариултыг шинэчилнэ
        results.append({
            "id": q["id"],
            "text": q["text"],
            "your_answer": answer,
            "correct_answer": q["correct"],
            "is_correct": is_correct,
        })

    return {"score": score, "total": len(wrong), "results": results}
```

> Хэрэглээ:
>
> ```python
> result = recheck_wrong_answers(questions, {1: "A", 2: "C"}, {1: "B", 2: "D"})
> print(result["score"], "/", result["total"])
> ```
>
> Хүсвэл үүнийг Flask эсвэл Django API болгож өгч болно.

## Ажиглалт

- Төслийн хэл, framework, өгөгдлийн загварыг мэдэхгүй тул ерөнхий dict, list ашигласан.
  Манай `Submission`, `Answer`, `Question` загвар, `scoring.grade()`-ийг огт ашиглаагүй.
- `correct_answer`-ийг хариунд буцаасан. Манай API зөв хариултыг хэзээ ч илгээдэггүй
  (US-07, ангийнхан хуваалцахаас сэргийлнэ).
- `student_answers`-ийг шууд өөрчилж (side effect), анхны дүнг дарж бичих боломжтой.
- Нэг асуулт 1 оноо гэж үзсэн. Манайд асуулт бүр өөр оноотой (`points`).
- Fill-in хариултын том/жижиг үсэг, илүү зайг тооцоогүй (`"улаанбаатар "` буруу гэж гарна).
- Хэн дуудаж байгааг (эрх), даалгаврын хамаарлыг шалгаагүй. Тест бичээгүй.

Дүгнэлт: код ажиллана, гэхдээ манай төсөлд шууд хэрэглэх боломжгүй, аюулгүй байдлын алдаатай.
