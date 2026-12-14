"""Maintenance-mode switch.

Set MAINTENANCE_MODE=True in the environment and restart: every visitor gets a
friendly 503 page, except staff users (so you can check the site) and the
health check (so uptime monitors and the load balancer see the real state).
"""
from django.conf import settings
from django.shortcuts import render

ALLOWED_PREFIXES = ("/healthz", "/admin/", "/static/")


class MaintenanceModeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "MAINTENANCE_MODE", False) and not self._exempt(request):
            response = render(request, "core/maintenance.html", status=503)
            response["Retry-After"] = "600"
            return response
        return self.get_response(request)

    @staticmethod
    def _exempt(request):
        if request.path.startswith(ALLOWED_PREFIXES):
            return True
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and user.is_staff)
