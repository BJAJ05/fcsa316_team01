"""Input validation and response representation for note endpoints (US-09)."""

from rest_framework import serializers

from .models import Note

MAX_BODY_LENGTH = 10_000
CLASSROOM_MESSAGE = "Ангийг сонгоно уу."
BODY_MESSAGE = "Тэмдэглэлээ бичнэ үү."

CLASSROOM_ERRORS = {
    "required": CLASSROOM_MESSAGE,
    "null": CLASSROOM_MESSAGE,
    "invalid": CLASSROOM_MESSAGE,
}
BODY_ERRORS = {
    "required": BODY_MESSAGE,
    "null": BODY_MESSAGE,
    "blank": BODY_MESSAGE,
    "invalid": "Тэмдэглэл буруу байна.",
    "max_length": "Тэмдэглэл {max_length} тэмдэгтээс урт байж болохгүй.",
}


# Input-only serializers: they validate data and never save it themselves
# (services.py does), so DRF's abstract create()/update() are intentionally not implemented.
class NoteQuerySerializer(serializers.Serializer):  # pylint: disable=abstract-method
    """Validate the optional `?classroom=<id>` when listing notes."""

    classroom = serializers.IntegerField(
        required=False, default=None, error_messages=CLASSROOM_ERRORS
    )


class NoteUpdateSerializer(serializers.Serializer):  # pylint: disable=abstract-method
    """Validate the new text of a note; its class cannot change."""

    body = serializers.CharField(max_length=MAX_BODY_LENGTH, error_messages=BODY_ERRORS)


class NoteCreateSerializer(NoteUpdateSerializer):  # pylint: disable=abstract-method
    """Validate a new note: its text and the class whose subject it is about."""

    classroom = serializers.IntegerField(error_messages=CLASSROOM_ERRORS)


class NoteSerializer(serializers.ModelSerializer):
    """A note with the class and subject it belongs to."""

    classroom_name = serializers.CharField(source="classroom.name", read_only=True)
    subject = serializers.CharField(source="classroom.subject", read_only=True)

    class Meta:
        model = Note
        fields = (
            "id",
            "classroom",
            "classroom_name",
            "subject",
            "body",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields
