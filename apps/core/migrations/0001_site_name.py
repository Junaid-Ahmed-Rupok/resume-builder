"""Name the site (used in sign-up and password emails) instead of Django's example.com."""
import os

from django.db import migrations


def set_site(apps, schema_editor):
    Site = apps.get_model("sites", "Site")
    domain = os.environ.get("SITE_DOMAIN") or os.environ.get("RENDER_EXTERNAL_HOSTNAME") or "localhost:8000"
    name = os.environ.get("SITE_NAME", "Seamline")
    Site.objects.update_or_create(pk=1, defaults={"domain": domain, "name": name})


class Migration(migrations.Migration):
    dependencies = [("sites", "0002_alter_domain_unique")]
    operations = [migrations.RunPython(set_site, migrations.RunPython.noop)]
