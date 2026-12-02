from django.urls import path

from . import views

app_name = "safety"

urlpatterns = [
    path("people/<str:username>/", views.person, name="person"),
    path("people/<str:username>/report/", views.report_person, name="report"),
    path("people/<str:username>/block/", views.block_person, name="block"),
    path("people/<str:username>/unblock/", views.unblock_person, name="unblock"),
    path("moderation/reports/", views.review_reports, name="review"),
    path("moderation/reports/<int:report_id>/uphold/", views.uphold_report, name="uphold"),
    path("moderation/reports/<int:report_id>/dismiss/", views.dismiss_report, name="dismiss"),
]
