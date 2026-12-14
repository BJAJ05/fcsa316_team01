"""Shared DRF throttling and localized failures for AI actions."""

from rest_framework.exceptions import APIException, Throttled
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .client import GenerationFailed

RATE_LIMIT_MESSAGE = "AI хүсэлтийн хязгаарт хүрлээ. Түр хүлээгээд дахин оролдоно уу."
ERROR_MESSAGES = {
    413: "AI-д илгээх мэдээлэл хэт урт байна.",
    429: RATE_LIMIT_MESSAGE,
    502: "AI хариуг боловсруулах боломжгүй байна. Дахин оролдоно уу.",
    503: "AI үйлчилгээ одоогоор боломжгүй байна.",
    504: "AI хариу өгөх хугацаа хэтэрлээ. Дахин оролдоно уу.",
}


class AIUserThrottle(UserRateThrottle):
    """Per-user limit shared by the two AI actions within a Django cache."""

    scope = "learning_ai"
    rate = "3/min"


class AIView(APIView):
    """Base view for the two role-restricted learning actions."""

    throttle_classes = [AIUserThrottle]

    def throttled(self, request, wait):
        error = Throttled(detail=RATE_LIMIT_MESSAGE)
        error.wait = wait
        raise error

    def handle_exception(self, exc):
        if isinstance(exc, GenerationFailed):
            error = APIException(ERROR_MESSAGES[exc.status])
            error.status_code = exc.status
            error.wait = exc.retry_after
            exc = error
        return super().handle_exception(exc)
