from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from apps.core import tools, views
from apps.core.sitemaps import SITEMAPS

urlpatterns = [
    path("", views.home, name="home"),
    path("healthz", views.healthz, name="healthz"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="django.contrib.sitemaps.views.sitemap"),
    path("", include("apps.documents.urls")),
    path("", include("apps.tailoring.urls")),
    path("", include("apps.jobs.urls")),
    path("", include("apps.scholar.urls")),
    path("", include("apps.billing.urls")),
    path("pricing/", views.pricing, name="pricing"),
    path("templates/", views.template_gallery, name="templates"),
    path("why-us/", views.why, name="why"),
    path("privacy/", views.privacy, name="privacy"),
    path("terms/", views.terms, name="terms"),
    path("examples/", views.examples, name="examples"),
    path("examples/<slug:slug>/", views.example, name="example"),
    path("tools/", tools.tools_index, name="tools"),
    path("tools/resume-match-checker/", tools.match_checker, name="tool_match"),
    path("tools/job-keyword-finder/", tools.keyword_finder, name="tool_keywords"),
    path("tools/bibtex-to-apa-ieee/", tools.bibtex_converter, name="tool_bibtex"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("accounts/delete/", views.delete_account, name="account_delete"),
    path("accounts/", include("allauth.urls")),
    path("i18n/", include("django.conf.urls.i18n")),
    path("admin/", admin.site.urls),
]
