"""Pages shown inside the Seamline Android app."""
from django.test import override_settings

APP_UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36 SeamlineAndroid/1.0"
GOOGLE = {"google": {"SCOPE": ["profile", "email"],
                     "APPS": [{"client_id": "test-id", "secret": "test-secret", "key": ""}]}}


def test_app_bridge_loads_only_inside_the_app(client, db):
    assert "js/app-bridge.js" not in client.get("/").content.decode()
    assert "js/app-bridge.js" in client.get("/", HTTP_USER_AGENT=APP_UA).content.decode()


@override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE)
def test_google_sign_in_is_hidden_inside_the_app(client, db):
    # Google refuses sign-in inside an app's web view, so the app shows email sign-in only.
    assert "Continue with Google" in client.get("/accounts/login/").content.decode()
    in_app = client.get("/accounts/login/", HTTP_USER_AGENT=APP_UA).content.decode()
    assert "Continue with Google" not in in_app and 'name="password"' in in_app


def test_android_project_names_the_same_user_agent_mark():
    from pathlib import Path

    from apps.core.context_processors import APP_USER_AGENT_MARK

    activity = next(Path(__file__).resolve().parents[3].glob("android/app/src/main/java/**/MainActivity.kt"))
    assert f'"{APP_USER_AGENT_MARK}' in activity.read_text()
