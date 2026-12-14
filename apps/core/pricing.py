"""Plans and regional prices, as the brief sets them.

Prices are shown from the visitor's country. In production Cloudflare tells us the
country (the CF-IPCountry header); on a laptop we guess from the browser language,
and anyone can switch region on the pricing page. The charge itself happens at the
payment provider (Step 9), which works out tax and currency.
"""
from __future__ import annotations

from dataclasses import dataclass

FREE_FEATURES = [
    "One resume or CV, built and downloaded as a PDF",
    "No email wall and no hidden fee",
    "Free PDFs carry one small line: “Made with {site}”",
    "Modern, Bangladesh format and Academic CV templates",
    "Job match score and suggestions to try",
    "Job tracker for up to 5 jobs",
    "English and বাংলা",
]
PREMIUM_FEATURES = [
    "Unlimited tailored versions, one for every job",
    "Job tracker beyond 5 jobs",
    "All templates",
    "Cover letters",
    "Tailoring to a program or professor",
    "BibTeX and ORCID (Open Researcher and Contributor ID) import",
    "Word (.docx) export",
    "No footer line on your PDFs",
]


@dataclass(frozen=True)
class Price:
    region: str
    label: str
    monthly: str
    yearly: str
    available: bool = True


PRICES = {
    "high": Price("high", "United States, UK, Europe, Canada, Australia and other higher-income countries", "$12", "$99"),
    "low": Price("low", "Lower-income countries", "$3", "$25"),
    "bd": Price("bd", "Bangladesh", "৳99", "৳799", available=False),
}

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
