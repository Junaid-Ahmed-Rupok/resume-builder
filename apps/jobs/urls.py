from django.urls import path

from . import views

app_name = "jobs"
urlpatterns = [
    path("jobs/", views.job_list, name="list"),
    path("jobs/new/", views.job_edit, name="new"),
    path("jobs/<int:pk>/", views.job_edit, name="edit"),
    path("jobs/<int:pk>/status/", views.job_status, name="status"),
    path("jobs/<int:pk>/delete/", views.job_delete, name="delete"),
    path("jobs/<int:pk>/tailor/", views.job_tailor, name="tailor"),
    path("cover-letters/", views.letter_list, name="letters"),
    path("cover-letters/new/", views.letter_new, name="letter_new"),
    path("cover-letters/<int:pk>/", views.letter_edit, name="letter_edit"),
    path("cover-letters/<int:pk>/delete/", views.letter_delete, name="letter_delete"),
    path("cover-letters/<int:pk>/pdf/", views.letter_pdf, name="letter_pdf"),
]
