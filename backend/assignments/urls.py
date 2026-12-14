"""URL routes for `assignments`, mounted at /api/assignments/ in config/urls.py."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.AssignmentListCreateView.as_view(), name="assignment-list-create"),
    path("<int:assignment_id>/", views.AssignmentDetailView.as_view(), name="assignment-detail"),
    path(
        "<int:assignment_id>/generate-questions/",
        views.GenerateQuestionsView.as_view(),
        name="generate-questions",
    ),
    path(
        "<int:assignment_id>/questions/",
        views.QuestionCreateView.as_view(),
        name="question-create",
    ),
    path(
        "<int:assignment_id>/questions/<int:question_id>/",
        views.QuestionDetailView.as_view(),
        name="question-detail",
    ),
    path(
        "<int:assignment_id>/attachments/",
        views.AttachmentCreateView.as_view(),
        name="attachment-create",
    ),
    path(
        "<int:assignment_id>/attachments/<int:attachment_id>/",
        views.AttachmentDetailView.as_view(),
        name="attachment-detail",
    ),
]
