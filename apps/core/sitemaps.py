"""sitemap.xml for search engines: public pages and the example pages."""
from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .examples import EXAMPLES


class _Base(Sitemap):
    changefreq = "monthly"

    @property
    def protocol(self):
        return "http" if settings.DEBUG else "https"


class PublicPages(_Base):
    def items(self):
        return ["home", "templates", "pricing", "why", "examples", "tools", "tool_match", "tool_keywords",
                "tool_bibtex", "privacy", "terms"]

    def location(self, item):
        return reverse(item)

    def priority(self, item):
        return 1.0 if item == "home" else 0.6


class ExamplePages(_Base):
    priority = 0.7

    def items(self):
        return EXAMPLES

    def location(self, item):
        return reverse("example", args=[item["slug"]])


SITEMAPS = {"pages": PublicPages, "examples": ExamplePages}
