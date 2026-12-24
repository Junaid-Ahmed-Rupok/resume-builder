import pytest

from apps.exports.pdf import _make_url_fetcher, html_to_pdf, render_document_html
from apps.exports.samples import INDUSTRY_SAMPLE


def test_fetcher_reads_own_static_files():
    resp = _make_url_fetcher().fetch("file:///static/css/resume-print.css")
    assert resp is not None


@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "file:///static/../config/settings.py",
    "http://169.254.169.254/latest/meta-data/",
    "https://example.com/x.png",
])
def test_fetcher_blocks_everything_else(url):
    with pytest.raises(ValueError):
        _make_url_fetcher().fetch(url)


def test_modern_template_makes_a_pdf():
    pdf = html_to_pdf(render_document_html("modern", INDUSTRY_SAMPLE), page_size="Letter")
    assert pdf.startswith(b"%PDF")


@pytest.mark.parametrize("template", ["modern", "classic", "minimal", "bd", "bold", "sidebar"])
def test_software_reads_bullets_under_their_own_job(template):
    """pypdf reads a PDF in drawing order, as simple applicant tracking systems do."""
    import io

    from pypdf import PdfReader

    pdf = html_to_pdf(render_document_html(template, INDUSTRY_SAMPLE))
    text = " ".join(" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(pdf)).pages)
    order = [text.index(x) for x in ("Northwind Retail", "Built a Power BI", "Worked with the IT team",
                                     "Brightpath Logistics", "Tracked delivery delays")]
    assert order == sorted(order)


def test_colour_theme_is_limited_to_our_colours():
    from apps.documents.schema import clean_document

    assert "--accent:#E11D48" in render_document_html("bold", clean_document({**INDUSTRY_SAMPLE, "accent": "#E11D48"}))
    assert clean_document({**INDUSTRY_SAMPLE, "accent": "red;}</style>"})["accent"] == ""
