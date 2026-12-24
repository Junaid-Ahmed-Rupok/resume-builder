"""Premium passes and regional prices.

A pass is one payment for a fixed time. It never renews: hidden renewals are the most
common complaint about the big resume builders, and not having them is our main promise.

Prices are shown from the visitor's country. In production Cloudflare tells us the
country (the CF-IPCountry header); on a laptop we guess from the browser language,
and anyone can switch region on the pricing page.
"""
from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings

FREE_FEATURES = [
    "One resume or CV, built and downloaded as a PDF",
    "Bring in your old resume from PDF, Word or pasted text",
    "Resume check: what to fix before you send it",
    "Match score and suggested edits for any job post",
    "Modern, Bangladesh format and Academic CV templates, in 8 colours",
    "Job tracker for up to 5 jobs",
    "English and বাংলা",
    "PDFs carry one small line: “Made with {site}”",
]
PREMIUM_FEATURES = [
    "A tailored version for every job, as many as you need",
    "All 7 templates, including Bold, Sidebar, Classic and Minimal",
    "Word (.docx) files you can edit",
    "Cover letters",
    "Job tracker without a limit",
    "Tailoring to a program or professor",
    "BibTeX and ORCID (Open Researcher and Contributor ID) import",
    "No “Made with” line on your PDFs",
]

PLANS = {
    "month": {"name": "30-day pass", "days": 30},
    "year": {"name": "1-year pass", "days": 365},
}


@dataclass(frozen=True)
class Price:
    region: str
    label: str
    month: str
    year: str

    def amount(self, plan: str) -> str:
        return {"month": self.month, "year": self.year}[plan]

    @property
    def available(self) -> bool:
        """At least one pass can be bought here today."""
        return any(can_buy(self.region, plan) for plan in PLANS)


PRICES = {
    "high": Price("high", "United States, UK, Europe, Canada, Australia and other higher-income countries", "$12", "$99"),
    "low": Price("low", "Lower-income countries", "$3", "$25"),
    "bd": Price("bd", "Bangladesh", "৳99", "৳799"),
}


def polar_product(region: str = "", plan: str = "", *, product_id: str = "") -> dict | None:
    """One pass sold through Polar, looked up by region and plan or by Polar's product id."""
    for (r, p), (link, pid) in settings.POLAR_PRODUCTS.items():
        if (product_id and pid == product_id) or (not product_id and (r, p) == (region, plan)):
            return {"region": r, "plan": p, "link": link, "product_id": pid}
    return None


def can_buy(region: str, plan: str) -> bool:
    if not settings.PAYMENTS_OPEN:
        return False
    if region == "bd":
        return bool(settings.BKASH_NUMBER)
    return bool(settings.POLAR_WEBHOOK_SECRET and polar_product(region, plan))


# Country codes (ISO 3166-1 alpha-2) that get the lower price. Based on the World Bank's
# low and lower-middle income groups; review it once a year (the groups change every July).
LOW_PRICE_COUNTRIES = set("""
AF AO BJ BF BI CV KH CM CF TD KM CD CG CI DJ EG ER SZ ET GM GH GN GW HT HN IN IR KE KI KG
LA LS LR MG MW ML MR FM MA MZ MM NP NI NE NG KP PK PG PH RW ST SN SL SB SO SS LK SD SY TJ TZ
TL TG TN UG UZ VU VN YE ZM ZW BO BT DZ JO LB MN NG PS WS
""".split())


def region_for_country(code: str | None) -> str:
    code = (code or "").upper()
    if code == "BD":
        return "bd"
    if code in LOW_PRICE_COUNTRIES:
        return "low"
    return "high"


def detect_region(request) -> str:
    chosen = request.GET.get("region")
    if chosen in PRICES:
        return chosen
    country = request.META.get("HTTP_CF_IPCOUNTRY")
    if not country:
        # "bn-BD,en;q=0.8" -> BD. Only a guess, which is why the page has a region switch.
        lang = (request.META.get("HTTP_ACCEPT_LANGUAGE") or "").split(",")[0]
        country = lang.split("-")[1] if "-" in lang else ("BD" if lang.lower().startswith("bn") else "")
    return region_for_country(country)
