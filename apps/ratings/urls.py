from django.urls import path

from . import views

app_name = "ratings"

urlpatterns = [
    path("people/<str:username>/rate/", views.rate_person, name="rate"),
]
