"""BibTeX acceptance test: 10 entries, expected APA 7 and IEEE output written in advance.

Covers single and many authors ("et al." rules for both styles), missing year,
journal article, conference paper, preprint, book chapter, thesis, DOI present
and absent, LaTeX special characters and Unicode names (including Bangla).
"""
from pathlib import Path

import pytest

from apps.scholar.bibtex import dedupe, parse_bibtex
from apps.scholar.cite import format_reference, to_html, to_text

BIB = (Path(__file__).parent / "fixtures" / "ten_entries.bib").read_text(encoding="utf-8")
ME = "Jahan, N."
BENCH = ", ".join(f"Name{i:02d}, Q." for i in range(1, 20))

EXPECTED = [
    ("journal",
     "Müller, J. (2021). Robust estimation under shift. Journal of Machine Learning Research, 22(4), 1–30. "
     "https://doi.org/10.5555/jmlr.2021.22",
     "J. Müller, “Robust estimation under shift,” Journal of Machine Learning Research, vol. 22, no. 4, "
     "pp. 1–30, 2021. doi: 10.5555/jmlr.2021.22."),
    ("conference",
     "Rahman, K., Jahan, N., & Chowdhury, T. (2023). Fair ranking for job search. In Proceedings of the ACM "
     "Conference on Fairness, Accountability, and Transparency (pp. 210–221). ACM.",
     "K. Rahman, N. Jahan, and T. Chowdhury, “Fair ranking for job search,” in Proceedings of the ACM Conference "
     "on Fairness, Accountability, and Transparency, 2023, pp. 210–221."),
    ("journal",
     "Ahmed, S., Jahan, N., Lee, M., Patel, R., Smith, J., Garcia, A., Kim, S., & Brown, L. (2022). Clinical risk "
     "scores that transfer across hospitals. Nature Medicine, 28, 1500–1508. https://doi.org/10.1038/s41591-022-0001",
     "S. Ahmed et al., “Clinical risk scores that transfer across hospitals,” Nature Medicine, vol. 28, "
     "pp. 1500–1508, 2022. doi: 10.1038/s41591-022-0001."),
    ("journal",
     f"{BENCH}, … Name22, Q. (2024). Large collaborative benchmark. Scientific Data, 11, 45.",
     "Q. Name01 et al., “Large collaborative benchmark,” Scientific Data, vol. 11, p. 45, 2024."),
    ("preprint",
     "Jahan, N., & Rahman, K. (n.d.). Calibrated ordinal regression [Preprint]. arXiv. "
     "https://doi.org/10.48550/arXiv.2401.01234",
     "N. Jahan and K. Rahman, “Calibrated ordinal regression,” arXiv, preprint. doi: 10.48550/arXiv.2401.01234."),
    ("chapter",
     "Chowdhury, T. (2020). Health data in low-resource settings. In Handbook of Global Health Informatics "
     "(pp. 77–95). Springer. https://doi.org/10.1007/978-3-030-00000-0_5",
     "T. Chowdhury, “Health data in low-resource settings,” in Handbook of Global Health Informatics, Springer, "
     "2020, pp. 77–95. doi: 10.1007/978-3-030-00000-0_5."),
    ("thesis",
     "Jahan, N. (2019). Learning under distribution shift [Doctoral dissertation, University of Toronto].",
     "N. Jahan, “Learning under distribution shift,” Ph.D. dissertation, University of Toronto, 2019."),
    ("journal",
     "Déy, A., & O'Brien, S. (2018). Bayesian methods for A/B testing: 50% faster & safer. Statistics & Computing, "
     "9, 12–20.",
     "A. Déy and S. O'Brien, “Bayesian methods for A/B testing: 50% faster & safer,” Statistics & Computing, "
     "vol. 9, pp. 12–20, 2018."),
    ("journal",
     "রহমান, ক., & জাহান, নু. (2022). বাংলা ভাষায় প্রশ্নোত্তর ব্যবস্থা. বাংলা একাডেমি পত্রিকা, 5.",
     "ক. রহমান and নু. জাহান, “বাংলা ভাষায় প্রশ্নোত্তর ব্যবস্থা,” বাংলা একাডেমি পত্রিকা, vol. 5, 2022."),
    ("journal",
     "van der Meer, P., Hossain, A. K., et al. (2017). Flood forecasting with satellite data. Water Resources "
     "Research, 53(2), 1001–1015.",
     "P. van der Meer et al., “Flood forecasting with satellite data,” Water Resources Research, vol. 53, no. 2, "
     "pp. 1001–1015, 2017."),
]


@pytest.fixture(scope="module")
def result():
    return parse_bibtex(BIB)


def test_all_ten_entries_import(result):
    assert len(result.publications) == 10
    assert [p["kind"] for p in result.publications] == [e[0] for e in EXPECTED]
    assert any("no year" in w for w in result.warnings)


@pytest.mark.parametrize("i", range(10))
def test_apa(result, i):
    assert to_text(format_reference(result.publications[i], "apa", ME)) == EXPECTED[i][1]


@pytest.mark.parametrize("i", range(10))
def test_ieee(result, i):
    assert to_text(format_reference(result.publications[i], "ieee", ME)) == EXPECTED[i][2]


def test_own_name_is_bold_in_both_styles(result):
    conf = result.publications[1]
    assert '<strong class="me">Jahan, N.</strong>' in to_html(format_reference(conf, "apa", ME))
    assert '<strong class="me">N. Jahan</strong>' in to_html(format_reference(conf, "ieee", ME))
    assert "<strong" not in to_html(format_reference(result.publications[0], "apa", ME))


def test_italics_and_escaping():
    pub = {"kind": "journal", "title": "<script>x</script>", "authors": ["A, B."], "venue": "J & K", "volume": "3",
           "year": "2020"}
    html = to_html(format_reference(pub, "apa"))
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "<i>J &amp; K</i>" in html and "<i>3</i>" in html


def test_bad_input_gives_warnings_not_errors():
    assert parse_bibtex("").warnings
    assert parse_bibtex("this is not bibtex").publications == []
    assert parse_bibtex("@article{x, author={A, B}}").warnings  # no title
    assert parse_bibtex("x" * 300_000).warnings


def test_dedupe_by_doi_and_title(result):
    pubs = result.publications
    new, skipped = dedupe(pubs[:3], [pubs[0], {**pubs[1], "title": "FAIR ranking for job search!"}, pubs[5]])
    assert skipped == 2 and new == [pubs[5]]
