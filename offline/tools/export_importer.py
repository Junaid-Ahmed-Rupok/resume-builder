"""Writes the website importer's answers for a set of pasted resumes to
offline/test/importer_expected.json, so the builder's JavaScript port (builder/importer.js)
can be checked against it.  Run from the repo root:  python offline/tools/export_importer.py
"""
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.test_settings")
import django  # noqa: E402

django.setup()

from apps.documents.importer import read_file, read_text  # noqa: E402
from apps.documents.tests.test_importer import PASTED  # noqa: E402
from apps.exports.samples import INDUSTRY_SAMPLE  # noqa: E402

texts = {"pasted": PASTED}
inputs = ROOT / "offline/test/importer_inputs"
for f in sorted(inputs.glob("*.txt")):
    texts[f.stem] = f.read_text(encoding="utf-8")
try:
    from apps.exports.tasks import make_pdf
    from apps.exports.word import build_docx
    for template in ("modern", "classic", "minimal"):
        texts["pdf-" + template] = read_file("cv.pdf", make_pdf(template, INDUSTRY_SAMPLE))
    texts["docx"] = read_file("cv.docx", build_docx(INDUSTRY_SAMPLE))
except Exception as e:  # noqa: BLE001
    print("skipped the PDF and Word inputs:", e)

cases = {name: {"text": t, "expected": read_text(t)} for name, t in texts.items()}
(ROOT / "offline/test/importer_expected.json").write_text(json.dumps(cases, ensure_ascii=False, indent=0), encoding="utf-8")
print(len(cases), "cases")
