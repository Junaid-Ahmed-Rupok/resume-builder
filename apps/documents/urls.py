from django.urls import path

from . import views

app_name = "documents"

urlpatterns = [
    path("editor/", views.editor, name="editor"),
    path("editor/<uuid:pk>/", views.editor, name="edit"),
    path("editor/preview/", views.preview, name="preview"),
    path("editor/import/", views.import_resume, name="import_resume"),
    path("documents/claim/", views.claim, name="claim"),
    path("documents/<uuid:pk>/save/", views.save, name="save"),
    path("documents/<uuid:pk>/delete/", views.delete, name="delete"),
    path("documents/<uuid:pk>/versions/", views.save_version, name="save_version"),
    path("export/", views.export_start, name="export"),
    path("export/word/", views.export_word, name="export_word"),
    path("export/<uuid:pk>/", views.export_status, name="export_status"),
    path("export/<uuid:pk>/download/", views.export_download, name="export_download"),
]
