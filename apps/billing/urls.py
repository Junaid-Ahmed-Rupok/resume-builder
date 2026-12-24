from django.urls import path

from . import views

app_name = "billing"

urlpatterns = [
    path("premium/", views.account, name="account"),
    path("premium/buy/<slug:plan>/", views.buy, name="buy"),
    path("premium/webhooks/polar/", views.polar_webhook, name="polar_webhook"),
]
