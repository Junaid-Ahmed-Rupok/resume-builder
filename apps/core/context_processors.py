from django.conf import settings

# The Android app adds this word to its browser's User-Agent (see android/app/.../MainActivity.kt).
APP_USER_AGENT_MARK = "SeamlineAndroid"


def in_app(request):
    """True when the page is shown inside the Seamline Android app."""
    return APP_USER_AGENT_MARK in request.META.get("HTTP_USER_AGENT", "")


def site(request):
    return {"SITE_NAME": settings.SITE_NAME, "CONTACT_EMAIL": settings.CONTACT_EMAIL, "IN_APP": in_app(request)}
