"""Free one-server hosting: health check and the owner's login."""
from django.contrib.auth import get_user_model
from django.core.management import call_command


def test_livez_needs_no_database_or_known_host(client):
    assert client.get("/livez", headers={"host": "10.0.0.7"}).status_code == 200


def test_owner_login_is_made_once_and_never_taken_over(db, monkeypatch):
    User = get_user_model()
    monkeypatch.setenv("OWNER_LOGIN_EMAIL", "Me@example.com")
    monkeypatch.setenv("OWNER_LOGIN_PASSWORD", "short")
    call_command("ensure_owner")
    assert not User.objects.exists()
    monkeypatch.setenv("OWNER_LOGIN_PASSWORD", "a-long-password-1")
    User.objects.create_user("x", "me@example.com", "pw-123456789")
    call_command("ensure_owner")
    assert not User.objects.filter(is_superuser=True).exists()
    User.objects.all().delete()
    call_command("ensure_owner")
    call_command("ensure_owner")
    assert User.objects.get().is_superuser
