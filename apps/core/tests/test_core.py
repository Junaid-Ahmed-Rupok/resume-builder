from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings


class HealthTests(TestCase):
    def test_healthz(self):
        r = self.client.get("/healthz")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"ok": True})

    def test_home(self):
        self.assertEqual(self.client.get("/").status_code, 200)


@override_settings(MAINTENANCE_MODE=True)
class MaintenanceModeTests(TestCase):
    def test_visitors_get_503(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r["Retry-After"], "600")
        self.assertContains(r, "back shortly", status_code=503)

    def test_healthz_still_answers(self):
        self.assertEqual(self.client.get("/healthz").status_code, 200)

    def test_staff_can_see_site(self):
        user = get_user_model().objects.create_user("admin", password="x-long-password-1", is_staff=True)
        self.client.force_login(user)
        self.assertEqual(self.client.get("/").status_code, 200)
