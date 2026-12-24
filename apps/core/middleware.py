"""Maintenance-mode switch.

Set MAINTENANCE_MODE=True in the environment and restart: every visitor gets a
friendly 503 page, except staff users (so you can check the site) and the
health check (so uptime monitors and the load balancer see the real state).
"""
from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render


class LiveCheckMiddleware:
    """Answer /livez before anything else runs: no database (so the host's health checks don't keep
    Neon awake), no HTTPS redirect and no host check. /healthz is the full check."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return HttpResponse("ok", content_type="text/plain") if request.path == "/livez" else self.get_response(request)


class ForwardedAddressMiddleware:
    """Behind one trusted proxy (TRUST_FORWARDED_FOR), use the visitor's address for rate limits, not the proxy's."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        first = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        if settings.TRUST_FORWARDED_FOR and first:
            request.META["REMOTE_ADDR"] = first
        return self.get_response(request)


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
