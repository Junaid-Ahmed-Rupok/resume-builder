from django.urls import path

from . import views

app_name = "tailoring"
urlpatterns = [
    path("tailor/analyze/", views.analyze, name="analyze"),
    path("tailor/program/", views.program, name="program"),
    path("tailor/demo/", views.demo, name="demo"),
]
