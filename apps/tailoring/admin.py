from django.contrib import admin

from .models import SkillTerm


@admin.register(SkillTerm)
class SkillTermAdmin(admin.ModelAdmin):
    list_display = ("label", "category", "group", "active", "updated")
    list_filter = ("category", "active")
    search_fields = ("label", "aliases")
