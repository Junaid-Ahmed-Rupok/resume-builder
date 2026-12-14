from django.urls import path

from . import views

app_name = "scholar"
urlpatterns = [
    path("publications/format/", views.demo, name="demo"),
    path("publications/import/bibtex/", views.import_bibtex, name="import_bibtex"),
    path("publications/import/orcid/", views.import_orcid, name="import_orcid"),
]
