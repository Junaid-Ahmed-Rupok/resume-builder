"""Settings for the test suite, so `pytest` works on a fresh clone with no `.env`.

Values already set in the environment (or in `.env` inside Docker) win over these defaults.
"""
import os
import tempfile

os.environ.setdefault("DJANGO_SECRET_KEY", "tests-only-not-secret")
os.environ.setdefault("DJANGO_DEBUG", "True")
os.environ.setdefault("MEDIA_ROOT", os.path.join(tempfile.gettempdir(), "seamline-test-media"))

from .settings import *  # noqa: E402,F401,F403

# PDF jobs run inside the request in tests, so results never depend on test order.
HUEY = {"huey_class": "huey.MemoryHuey", "name": "resume-tests", "immediate": True}
