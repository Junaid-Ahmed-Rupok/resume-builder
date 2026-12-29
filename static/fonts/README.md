Fonts bundled with the project (self-hosted, no Google Fonts requests):

- Inter (The Inter Project Authors), SIL Open Font License 1.1
- Noto Sans Bengali, Noto Serif, Noto Serif Bengali (Google / Noto project), SIL Open Font License 1.1
- Anek Latin and Anek Bangla (Ek Type), SIL Open Font License 1.1: headings on the website

`web/` holds small WOFF2 files for browsers, cut from `print/` by `scripts/make_web_fonts.py`; `print/` holds OTF/TTF files that WeasyPrint embeds in PDFs.
The license text is in OFL.txt. The OFL allows bundling and embedding in software and documents.
