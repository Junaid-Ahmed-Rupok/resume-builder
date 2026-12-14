from django.apps import AppConfig


class TailoringConfig(AppConfig):
    name = "apps.tailoring"

    def ready(self):
        from django.db.models.signals import post_delete, post_save

        from . import skills
        from .models import SkillTerm

        def admin_terms():
            # Reads the table once per dictionary build; the build is cached
            # until a SkillTerm changes.
            return [t.to_skill() for t in SkillTerm.objects.filter(active=True)]

        skills.register_provider(admin_terms)

        def refresh(**kwargs):
            skills.build_dictionary.cache_clear()

        post_save.connect(refresh, sender=SkillTerm, dispatch_uid="skillterm-save")
        post_delete.connect(refresh, sender=SkillTerm, dispatch_uid="skillterm-delete")
