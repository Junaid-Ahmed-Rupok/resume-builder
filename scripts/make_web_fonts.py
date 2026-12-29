"""Cut small WOFF2 files for browsers out of the print fonts, so the preview breaks lines like the PDF.

    pip install fonttools brotli
    python scripts/make_web_fonts.py

"-latin" files hold Western European letters and punctuation; browsers fetch the full "-more" file only
when a page has other letters (unicode-range in static/src/input.css and static/css/resume-fonts-web.css).
"""
from pathlib import Path

from fontTools.subset import Options, Subsetter, load_font, save_font

ROOT = Path(__file__).resolve().parent.parent / "static" / "fonts"
LATIN = [(0x0, 0xFF), (0x131, 0x131), (0x152, 0x153), (0x2BB, 0x2BC), (0x2C6, 0x2C6), (0x2DA, 0x2DA), (0x2DC, 0x2DC),
         (0x2000, 0x206F), (0x20A0, 0x20BF), (0x9F3, 0x9F3), (0x2122, 0x2122), (0x2190, 0x2193), (0x2212, 0x2212)]
FONTS = ["Inter-Regular.otf", "Inter-Medium.otf", "Inter-SemiBold.otf", "Inter-Bold.otf", "Inter-Italic.otf",
         "NotoSerif-Regular.ttf", "NotoSerif-Italic.ttf", "NotoSerif-Bold.ttf"]
BANGLA = ["NotoSansBengali-Regular.ttf", "NotoSansBengali-Bold.ttf", "NotoSerifBengali-Regular.ttf", "NotoSerifBengali-Bold.ttf"]


def cut(name, suffix, codes, features):
    options = Options()
    options.flavor = "woff2"
    options.layout_features = features
    font = load_font(str(ROOT / "print" / name), options)
    subsetter = Subsetter(options)
    subsetter.populate(unicodes=codes if codes else font.getBestCmap().keys())
    subsetter.subset(font)
    out = ROOT / "web" / f"{Path(name).stem}{suffix}.woff2"
    save_font(font, str(out), options)
    print(out.name, out.stat().st_size // 1024, "KB")


latin = [c for a, b in LATIN for c in range(a, b + 1)]
basic = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk", "tnum"]
for f in FONTS:
    cut(f, "-latin", latin, basic)
    cut(f, "-more", None, basic)
for f in BANGLA:
    cut(f, "", None, ["*"])
