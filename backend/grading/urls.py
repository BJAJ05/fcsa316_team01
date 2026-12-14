"""URL routes for `grading`, mounted at /api/submissions/ in config/urls.py."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.SubmissionCreateView.as_view(), name="submission-create"),
    path("<int:submission_id>/", views.SubmissionDetailView.as_view(), name="submission-detail"),
    path(
        "<int:submission_id>/questions/<int:question_id>/explain/",
        views.ExplainMistakeView.as_view(),
        name="explain-mistake",
    ),
    # US-08: retry the questions answered wrong
    path(
        "<int:submission_id>/mistakes/", views.MistakesView.as_view(), name="submission-mistakes"
    ),
    path("<int:submission_id>/retry/", views.RetryView.as_view(), name="submission-retry"),
]
