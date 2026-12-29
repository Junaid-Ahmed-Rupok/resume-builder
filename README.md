# Seamline (working name): resume and CV builder

[![Download the Android app (APK)](https://img.shields.io/badge/Download-Android%20APK-3DDC84?logo=android&logoColor=white&style=for-the-badge)](https://github.com/Junaid-Ahmed-Rupok/resume-builder/releases/latest/download/Seamline.apk)
[![Download for Windows](https://img.shields.io/badge/Download-Windows%20app-0078D4?logo=windows&logoColor=white&style=for-the-badge)](https://github.com/Junaid-Ahmed-Rupok/resume-builder/releases/latest/download/Seamline-Windows-Setup.exe)
&nbsp;[All versions](https://github.com/Junaid-Ahmed-Rupok/resume-builder/releases)

Both apps work straight after download: no internet, no account. Your resumes stay on your device.

Seamline is a resume and CV (curriculum vitae) builder for job seekers and researchers, made in Dhaka.
Write once, then tailor your resume to any job post: Seamline reads the job description, scores how
well your resume matches, and suggests honest edits without inventing experience. Academic users get
a CV that builds itself from BibTeX or ORCID (Open Researcher and Contributor ID) records, with
publications formatted in APA (American Psychological Association) or IEEE (Institute of Electrical
and Electronics Engineers) style and your name in bold.

- Brings in an old resume from PDF, Word or pasted text
- Resume check that finds spelling slips and weak lines as you type, and takes you to each one
- Seven templates in eight colours, in English and Bangla
- Free PDF download, no account needed; Word (.docx) export with Premium
- Job tracker, cover letters, and a saved version of your resume for each job
- Premium is a pass that never renews: bKash in Bangladesh, cards (through Polar) everywhere else
- Apps for Android phones and Windows PCs that work offline (see [Apps](#apps-for-android-and-windows))

Django 5.2 LTS (long-term support), PostgreSQL, HTMX, Tailwind CSS (standalone CLI, no Node.js),
WeasyPrint for PDFs, Huey for background jobs. Runs in Docker.

![Seamline's home page: threads weaving a resume](docs/screenshots/site-home.png)

![The editor, with the resume check](docs/screenshots/site-editor.png)

**Put it online for free and make a first sale:** [docs/first-sale.md](docs/first-sale.md). **Why it works the way it does:** [docs/ux-research.md](docs/ux-research.md)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Junaid-Ahmed-Rupok/resume-builder)

## What the PDFs look like

These are real exports from the app's PDF engine (WeasyPrint), made from the built-in sample resumes by `acceptance/run_acceptance.py`.

![Six resume templates: Modern, Classic and Minimal in English, Bangladesh and Modern in Bangla, and the academic CV](docs/screenshots/templates-gallery.png)

Top row: Modern, Classic and Minimal. Bottom row: the Bangladesh template, Modern in Bangla, and page 1 of a 4-page academic CV.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/template-modern-en.png" alt="Modern template, full page"></td>
<td width="50%"><img src="docs/screenshots/template-academic-1.png" alt="Academic CV, first page"></td>
</tr>
<tr>
<td align="center">Modern template (free)</td>
<td align="center">Academic CV, page 1</td>
</tr>
</table>

To redo the pictures of the site, run it and then `python scripts/take_screenshots.py`. It saves them to `docs/screenshots/site-*.png`.

## Start (Windows, see the Step 2 guide for the full walkthrough)

```powershell
copy .env.example .env          # then set DJANGO_SECRET_KEY in .env
tools\tailwindcss.exe -i static/src/input.css -o static/css/app.css --watch   # own window
docker compose up --build
docker compose exec web python manage.py migrate
```

Open http://localhost:8000.

## Checks

```powershell
docker compose exec web pytest                              # unit tests
# or without Docker: pip install -r requirements.txt -r requirements-dev.txt, then pytest
docker compose exec web python acceptance/run_acceptance.py # PDF template acceptance test
docker compose exec web python manage.py render_mockups     # design mockups -> mockups/dist/
python scripts/check_contrast.py                            # colour contrast
```

## Layout

- `config/` settings and URLs. All secrets come from environment variables; `.env` is never committed.
- `apps/core/` home page, health check, maintenance mode, `{% icon %}` tag, mockup renderer.
- `apps/tailoring/engine.py` interface for `analyze_jd`, `score_match`, `suggest_bullet_edits` (built in Step 4).
- `apps/billing/` Premium passes: bKash (approved by hand), Polar webhook, admin.
- `apps/documents/importer.py` reads an old resume into the editor.
- `apps/exports/` PDF rendering (`pdf.py`), background task (`tasks.py`), sample documents.
- `templates/documents/` the seven document templates.
- `templates/mockups/` the Step 3 screen designs.
- `static/` Tailwind source, print CSS, fonts, icons, vendored Alpine.js and htmx.
- `docs/design-system.md` colours, contrast results, type, components.

## Apps for Android and Windows

- **Android phone:** [download Seamline.apk](https://github.com/Junaid-Ahmed-Rupok/resume-builder/releases/latest/download/Seamline.apk) (Android 7 or newer).
  Open the file on the phone and allow installing from this source when asked.
- **Windows PC:** [download Seamline-Windows-Setup.exe](https://github.com/Junaid-Ahmed-Rupok/resume-builder/releases/latest/download/Seamline-Windows-Setup.exe)
  and open it; Seamline installs and opens by itself, with a desktop shortcut. Or use
  [Seamline-Windows-Portable.exe](https://github.com/Junaid-Ahmed-Rupok/resume-builder/releases/latest/download/Seamline-Windows-Portable.exe), which runs
  without installing. If Windows says "Windows protected your PC", click **More info**, then **Run anyway**
  (the app isn't code-signed yet).

Both apps carry the same offline builder: start a new resume or try the sample, fill in your
details, pick a template (Bold, Sidebar, Modern, Bangladesh, Classic or Minimal) and a colour, choose
English or Bangla headings, and press **Save PDF**. **Back up** saves a copy of a resume as a file,
and **Restore a backup** brings it back on any device.

**Tailor to a job:** the screen has two boxes. In the first, paste your CV or write your details (name,
contact, jobs with dates, education, skills), or fill it from a saved CV. In the second, paste the job
post. The app reads your details the same way the website's resume import does, then makes a CV for that role. It puts the
bullets, projects and skills that fit the post first, uses the post's words for things you've already
done, adds those skills to your summary, and shows a job match score before and after. Anything new
(a skill you didn't list, the job title as your headline) is added only when you tick that it's true.
Then press **Save PDF**. It uses the website's tailoring engine and skills list, runs on the device,
and needs no internet or AI service.

Where the code is:

- `offline/builder/`: the offline builder (plain HTML, CSS and JavaScript, the same templates as the
  website). Tests: `cd offline && npm ci && npm test`.
- `android/`: the Android app. See `android/README.md` (signing key, and making the app open the
  website once it's online).
- `desktop/`: the Windows app (Electron). `cd desktop && npm ci && npm start` runs it.
- `.github/workflows/apps.yml`: builds both, checks them (tests, real Chrome, an Android emulator,
  Windows) and puts them on the **Releases** page.

## Going live and running it

- `docs/deploy.md`: server setup (Oracle Cloud), Neon, Cloudflare R2, HTTPS, measurements, monitoring,
  backups and the plan for moving hosts in under 2 hours.
- `docs/prelaunch-checklist.md`: everything to tick before taking payments.
- `deploy/`: production Docker Compose file, Nginx config, one-time server setup script.
- `python manage.py backup_db` / `restore_backup latest --target-url ...` / `measure`.

## Before every push

Run `git log -3` and check that every commit shows only your own name and has no
"Co-Authored-By" line.

---

## 👨‍💻 About the Developer

<div align="center">
<img src="https://avatars.githubusercontent.com/Junaid-Ahmed-Rupok" width="100" style="border-radius:50%"/>

### Sarder Junaid Ahmed
**Data Scientist & Machine Learning Engineer** · B.Sc. in CSE, RUET (Rajshahi University of Engineering & Technology), 2025

*Transforming complex data into strategic decisions through rigorous statistical modeling and production-ready machine learning systems.*

[![GitHub](https://img.shields.io/badge/GitHub-Junaid--Ahmed--Rupok-181717?logo=github)](https://github.com/Junaid-Ahmed-Rupok)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Sarder%20Junaid%20Ahmed-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/sarder-junaid-ahmed-059b68240/)
[![Portfolio](https://img.shields.io/badge/Portfolio-junaid--ahmed--rupok.github.io-1E88E5?logo=githubpages&logoColor=white)](https://junaid-ahmed-rupok.github.io/__portfolio__Yes/)
[![Email](https://img.shields.io/badge/Email-junaidahmedrupok%40gmail.com-EA4335?logo=gmail&logoColor=white)](mailto:junaidahmedrupok@gmail.com)
[![Fiverr](https://img.shields.io/badge/Fiverr-Hire%20me-1DBF73?logo=fiverr&logoColor=white)](https://www.fiverr.com/junaid_rupok)
</div>

**Need something like this built?** I take on similar projects (machine learning, AI chatbots, data analysis, research experiments). [Hire me on Fiverr](https://www.fiverr.com/junaid_rupok).


**Specializations:** Statistical ML · Causal Inference · Trustworthy AI · Fairness-Aware ML · RAG Systems

**Selected Research:**
- 📄 **Ahmed, S.J.** et al. (2026). *Machine Learning for Crime Classification: A Fairness-Aware Approach to Class Imbalance.* Journal of Machine Learning and Applications, 2(1), 9–17. [DOI: 10.61577/jmla.2026.100002](https://doi.org/10.61577/jmla.2026.100002)
- 📄 **Ahmed, S.J.** et al. (2026). *Machine Learning for Crime Classification: A Fairness-Aware Approach to Class Imbalance.* IEEE SPICSCON 2026, BAUET, Bangladesh (Aug 13–14, 2026). **Accepted for Presentation** — IEEE Xplore.
- 📄 **Ahmed, S.J.** et al. (2026). *CF-EGAT: A Causal Fairness-Aware Equity Graph Attention Network for Country-Level Environmental Livability Classification.* SPECTRA 2026. 🏆 **1st Best Paper Award**
- 📄 **Ahmed, S.J.** (2025). *Multi-Dimensional Statistical Similarity for Governance Classification: Beyond Arbitrary Thresholds.* APMEE 2025. 🏆 **Best Research Paper Award**
- 📄 **Ahmed, S.J.** (2026). *DeepEnMap: Ordinal-Aware Multi-Modal Deep Learning for Energy Poverty Risk Mapping.* IEMIS 2026, University of British Columbia, Vancouver, Canada (Aug 10–12, 2026). **Accepted for Presentation** — Springer LNNS Series (Scopus, EI-Compendex, DBLP, ISI Proceedings).
- 📄 **Ahmed, S.J.** (2026). *Density-Decoupled, Mask-Ablated Segmentation-Guided Diffusion for Controllable Mammography Synthesis: A Preliminary Study.* IEMIS 2026, University of British Columbia, Vancouver, Canada (Aug 10–12, 2026). **Accepted for Presentation** — Springer LNNS Series (Scopus, EI-Compendex, DBLP, ISI Proceedings).
- 📄 **Ahmed, S.J.**, Islam Nahian, M.T., & Kwoshik, M.H.R. (2026). *Environmental Livability Assessment via Adaptive Bootstrap-Retrained SHAP and Statistically-Constrained Pareto Counterfactuals: A Cross-National Analysis.* IEEE SPICSCON 2026, BAUET, Bangladesh (Aug 13–14, 2026). **Accepted for Presentation** — IEEE Xplore.
- 📄 **Ahmed, S.J.** (2026). *DemocracyGuard: Testing a Divergence-Index Reconciliation of Subjective and Objective Democracy Indicators for Forecasting Adverse Regime Transitions.* **Under Review**, Transactions on Machine Learning Research (TMLR) — Q1, Top-Tier Journal.
- 📄 **Ahmed, S.J.** (2026). *FAI: Feature-Wise Adaptive Imputation via Downstream-Aware Method Selection.* **Under Review**, ICISET 2026 (IEEE Xplore).

**Other Deployed Projects:**
- 🔬 [ReproHub](https://reproapp-8jb7vbhnqyltxq23bsr8xn.streamlit.app/) — Automated research reproducibility platform with composite scoring across 11 statistical tests
- 📊 [StatsPro](https://statistical-analysis-app-7axetqtx75ncuu7fr8irxj.streamlit.app/) — AI-powered statistical analysis platform with automated CSV-to-report workflows

**Honors:**
🏆 1st Best Paper — SPECTRA 2026 &nbsp;·&nbsp;
🏆 Best Research Paper — APMEE 2025 &nbsp;·&nbsp;
🎖️ Esteemed Alumni Award — YLRL RUET 2024 &nbsp;·&nbsp;
⭐ Perfect GPA 5.00/5.00 — SSC & HSC &nbsp;·&nbsp;
🎓 National Merit Scholarship — 2009 & 2013

---
