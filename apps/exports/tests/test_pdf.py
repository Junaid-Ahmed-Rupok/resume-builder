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
