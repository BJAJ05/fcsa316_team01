"""Allowed internal requests and validated question drafts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class GenerateRequest(StrictModel):
    purpose: Literal["explanation", "question_variations"]
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    response_format: Literal["text", "json"]

    @model_validator(mode="after")
    def check_format(self):
        expected = "text" if self.purpose == "explanation" else "json"
        if self.response_format != expected:
            raise ValueError("Unsupported response format for purpose")
        return self


class Choice(StrictModel):
    text: ShortText
    is_correct: bool


class Question(StrictModel):
    kind: Literal["multiple_choice", "fill_in"]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    points: int = Field(ge=1, le=100)


class MultipleChoice(Question):
    kind: Literal["multiple_choice"]
    choices: list[Choice] = Field(min_length=2, max_length=6)

    @model_validator(mode="after")
    def check_correct_choice(self):
        if sum(choice.is_correct for choice in self.choices) != 1:
            raise ValueError("Exactly one correct choice is required")
        return self


class FillIn(Question):
    kind: Literal["fill_in"]
    correct_answer: ShortText


class QuestionDrafts(StrictModel):
    questions: list[MultipleChoice | FillIn] = Field(min_length=1, max_length=3)


def question_schema():
    """Use Gemini's supported JSON Schema subset, with stricter checks after generation."""
    common = {"text": {"type": "string"}, "points": {"type": "integer", "minimum": 1, "maximum": 100}}
    choices = {
        "type": "array", "minItems": 2, "maxItems": 6,
        "items": {
            "type": "object",
            "properties": {"text": {"type": "string"}, "is_correct": {"type": "boolean"}},
            "required": ["text", "is_correct"],
            "additionalProperties": False,
        },
    }
    variants = []
    for kind, field, schema in (
        ("multiple_choice", "choices", choices),
        ("fill_in", "correct_answer", {"type": "string"}),
    ):
        properties = {**common, "kind": {"type": "string", "enum": [kind]}, field: schema}
        variants.append({
            "type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False,
        })
    return {
        "type": "object",
        "properties": {"questions": {
            "type": "array", "minItems": 1, "maxItems": 3, "items": {"anyOf": variants},
        }},
        "required": ["questions"],
        "additionalProperties": False,
    }
