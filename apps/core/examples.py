"""Ten example resumes and CVs for the public example pages (Step 11).

Every person, company and number here is made up. Each example is a complete
document in the editor's format, so "Use this example" opens it ready to edit.
"""
from __future__ import annotations

import copy

from apps.exports.samples import ACADEMIC_SAMPLE, BD_SAMPLE, INDUSTRY_SAMPLE


def _doc(name, headline, summary, experience, education, skills, *, location="Dhaka, Bangladesh",
         email=None, projects=None, languages=("English (fluent)", "Bangla (native)")):
    first = name.split()[0].lower()
    return {
        "schema_version": 1, "doc_type": "industry", "lang": "en",
        "basics": {"name": name, "headline": headline, "email": email or f"{first}@example.com",
                   "phone": "+880 1700-000000", "location": location, "links": [], "summary": summary},
        "experience": [{"role": r, "company": c, "location": loc, "start": s, "end": e, "bullets": list(b)}
                       for r, c, loc, s, e, b in experience],
        "projects": [{"name": n, "link": "", "bullets": list(b)} for n, b in (projects or [])],
        "education": [{"degree": d, "school": sc, "location": loc, "start": s, "end": e, "details": det}
                      for d, sc, loc, s, e, det in education],
        "skills": [{"group": g, "items": list(i)} for g, i in skills],
        "languages": list(languages),
    }


EXAMPLES = [
    {
        "slug": "software-engineer-resume", "title": "Software engineer resume example", "role": "Software engineer",
        "template": "modern",
        "intro": "A backend-leaning software engineer with three years of experience. Each bullet names the tool, "
                 "what was built and a result someone can check.",
        "tips": ["Lead each bullet with what you built, then the technology, then the result.",
                 "Name the exact tools the job post names (PostgreSQL, not just “databases”).",
                 "Link one project people can open, and keep it to one line."],
        "keywords": ["Python", "Django", "PostgreSQL", "REST APIs", "Docker", "AWS", "CI/CD", "Unit testing"],
        "doc": _doc("Tanvir Hasan", "Software Engineer",
                    "Backend engineer with 3 years building Python and Django services for payments and logistics. "
                    "I care about clear APIs, tests that catch real bugs and deployments nobody worries about.",
                    [("Software Engineer", "Kite Payments Ltd.", "Dhaka", "Apr 2023", "Present",
                      ["Built a Django REST API for merchant payouts handling 25,000 requests a day.",
                       "Cut average API response time from 480 ms to 140 ms by adding PostgreSQL indexes and caching.",
                       "Set up a CI/CD pipeline with GitHub Actions and Docker, so a release takes 10 minutes, not an afternoon.",
                       "Raised test coverage of the billing service from 35% to 82%."]),
                     ("Junior Developer", "Meghna Logistics", "Dhaka", "Jul 2021", "Mar 2023",
                      ["Wrote a route-tracking service in Python that 300 drivers use daily.",
                       "Moved file storage to AWS S3, removing a server and saving about $90 a month."])],
                    [("B.Sc. in Computer Science and Engineering", "Khulna University of Engineering & Technology",
                      "Khulna", "2017", "2021", "CGPA 3.55 / 4.00")],
                    [("Languages", ["Python", "JavaScript", "SQL"]), ("Frameworks", ["Django", "Django REST Framework", "FastAPI"]),
                     ("Tools", ["PostgreSQL", "Docker", "AWS", "GitHub Actions", "Redis"])],
                    projects=[("Open-source contribution", ["Fixed a timezone bug in a popular Django package (merged)."])]),
    },
    {
        "slug": "data-analyst-resume", "title": "Data analyst resume example", "role": "Data analyst",
        "template": "modern",
        "intro": "A data analyst with three years in retail and logistics. Numbers in every bullet show the size "
                 "of the work and what changed because of it.",
        "tips": ["Say what the analysis changed, not only what you analysed.",
                 "List the tools you use every week first.",
                 "Show one dashboard or project people actually used."],
        "keywords": ["SQL", "Python", "Power BI", "Tableau", "Excel", "A/B testing", "Data cleaning", "Stakeholders"],
        "doc": copy.deepcopy(INDUSTRY_SAMPLE),
    },
    {
        "slug": "fresh-graduate-resume-bangladesh", "title": "Fresh graduate resume example (Bangladesh format)",
        "role": "Fresh graduate", "template": "bd",
        "intro": "The format many Bangladeshi employers expect: career objective, academic results, and personal "
                 "details, with an optional photo. Bangla and English sit together without breaking.",
        "tips": ["Keep the career objective to two lines about the job you want.",
                 "Give results as CGPA out of 4.00, and SSC and HSC results if the employer asks.",
                 "Add only the personal details the job advert asks for."],
        "keywords": ["MS Office", "Communication", "Teamwork", "Internship", "Bangla typing", "Presentation"],
        "doc": copy.deepcopy(BD_SAMPLE),
    },
    {
        "slug": "marketing-executive-resume", "title": "Marketing executive resume example", "role": "Marketing executive",
        "template": "minimal",
        "intro": "A digital marketing executive with campaign results that a hiring manager can compare: reach, "
                 "cost per lead and sales.",
        "tips": ["Give the budget size and the result for each campaign.",
                 "Name the platforms (Meta Ads, Google Ads) the job post mentions.",
                 "Keep creative work to one bullet with a link."],
        "keywords": ["Digital marketing", "Meta Ads", "Google Ads", "SEO", "Content strategy", "Google Analytics", "Budget"],
        "doc": _doc("Nabila Chowdhury", "Marketing Executive",
                    "Marketing executive with 4 years running paid and organic campaigns for consumer brands. "
                    "I plan with data and report results in money, not likes.",
                    [("Marketing Executive", "Shapla Foods", "Dhaka", "Feb 2022", "Present",
                      ["Ran Meta Ads and Google Ads campaigns with a ৳1.2 million yearly budget.",
                       "Cut cost per lead by 38% in six months by testing landing pages and audiences.",
                       "Grew organic search traffic from 8,000 to 21,000 visits a month with an SEO content plan.",
                       "Report campaign results to the head of sales every week in Google Analytics and Looker Studio."]),
                     ("Marketing Associate", "Rupali Lifestyle", "Dhaka", "Jan 2020", "Jan 2022",
                      ["Managed social media for 3 brands with 400,000 followers in total.",
                       "Organised a Eid campaign that brought in 1,900 online orders in two weeks."])],
                    [("BBA in Marketing", "North South University", "Dhaka", "2015", "2019", "CGPA 3.40 / 4.00")],
                    [("Advertising", ["Meta Ads", "Google Ads", "LinkedIn Ads"]),
                     ("Analytics", ["Google Analytics 4", "Looker Studio", "Excel"]),
                     ("Content", ["SEO", "Copywriting", "Canva"])]),
    },
    {
        "slug": "accountant-resume", "title": "Accountant resume example", "role": "Accountant",
        "template": "classic",
        "intro": "An accountant working toward a professional qualification, with clear evidence of accuracy, "
                 "deadlines met and systems used.",
        "tips": ["Name the accounting software and the standards you work to (IFRS, VAT rules).",
                 "Show deadlines met and errors caught, with numbers.",
                 "Put your professional qualification and its status near the top."],
        "keywords": ["IFRS", "Reconciliation", "VAT", "Tally", "Excel", "Month-end close", "Audit", "Accounts payable"],
        "doc": _doc("Rafiq Ahmed", "Accountant",
                    "Accountant with 5 years in manufacturing, part-qualified ICAB (CA) candidate. I close the books on "
                    "time, keep audits calm and like turning manual work into clean spreadsheets.",
                    [("Accountant", "Padma Textiles Ltd.", "Gazipur", "Jun 2021", "Present",
                      ["Lead the month-end close for a ৳80 crore business, cutting it from 9 to 5 working days.",
                       "Reconcile 14 bank accounts monthly in Tally and Excel with no unresolved items at year end.",
                       "Prepared VAT and withholding tax returns and handled two NBR (National Board of Revenue) reviews without penalty.",
                       "Supported the external audit as main contact, answering 120 queries within the deadline."]),
                     ("Junior Accountant", "Karnaphuli Traders", "Chattogram", "Jan 2019", "May 2021",
                      ["Processed 600 supplier invoices a month and cleared a 3-month backlog in 6 weeks."])],
                    [("M.Com in Accounting", "University of Chittagong", "Chattogram", "2017", "2018", "First class"),
                     ("ICAB Chartered Accountancy", "Institute of Chartered Accountants of Bangladesh", "Dhaka", "2020",
                      "Present", "Professional level, 9 of 15 papers passed")],
                    [("Accounting", ["IFRS", "Month-end close", "Reconciliation", "Accounts payable", "Fixed assets"]),
                     ("Tax", ["VAT", "Withholding tax"]), ("Software", ["Tally ERP", "Excel (Power Query)", "QuickBooks"])]),
    },
    {
        "slug": "teacher-resume", "title": "Teacher resume example", "role": "Teacher",
        "template": "modern",
        "intro": "A secondary school science teacher. The bullets show results for students, not only duties.",
        "tips": ["Give exam results or improvements for your classes.",
                 "Name the curriculum (national, English medium, IGCSE) and subjects.",
                 "Include clubs or events you started; schools value them."],
        "keywords": ["Lesson planning", "IGCSE", "Classroom management", "Assessment", "Science", "Parent communication"],
        "doc": _doc("Sharmin Akter", "Science Teacher",
                    "Science teacher with 6 years teaching physics and chemistry to grades 8 to 10 in an English-medium "
                    "school. I plan hands-on lessons and track every student's progress.",
                    [("Senior Science Teacher", "Lakeside International School", "Dhaka", "Jan 2021", "Present",
                      ["Teach IGCSE physics and chemistry to 140 students across 5 classes.",
                       "Raised the share of A and A* grades in IGCSE physics from 41% to 63% over two years.",
                       "Started a science club of 35 students that won 2 national olympiad medals.",
                       "Run termly progress meetings with parents and share a short report for each student."]),
                     ("Science Teacher", "Green Field High School", "Rajshahi", "Jan 2018", "Dec 2020",
                      ["Designed 40 practical lessons using low-cost materials for a school without a lab."])],
                    [("M.Sc. in Physics", "University of Rajshahi", "Rajshahi", "2016", "2017", "First class"),
                     ("B.Ed.", "Bangladesh Open University", "Dhaka", "2019", "2020", "")],
                    [("Teaching", ["Lesson planning", "Assessment design", "Classroom management", "Differentiated teaching"]),
                     ("Curriculum", ["IGCSE", "National curriculum (SSC)"]), ("Tools", ["Google Classroom", "PowerPoint"])]),
    },
    {
        "slug": "civil-engineer-resume", "title": "Civil engineer resume example", "role": "Civil engineer",
        "template": "classic",
        "intro": "A site and design engineer with projects described by size, budget and the engineer's own part.",
        "tips": ["Give each project's size or value and your exact role in it.",
                 "Name design codes and software (BNBC, ETABS, AutoCAD).",
                 "Mention safety records if you supervised sites."],
        "keywords": ["AutoCAD", "ETABS", "BNBC", "Site supervision", "Quantity estimation", "Structural design", "Safety"],
        "doc": _doc("Mahmud Karim", "Civil Engineer",
                    "Civil engineer with 4 years in structural design and site supervision for residential and "
                    "commercial buildings up to 14 storeys.",
                    [("Structural Engineer", "Bashundhara Builders", "Dhaka", "Mar 2022", "Present",
                      ["Designed the structure of three 10 to 14 storey buildings in ETABS to BNBC 2020.",
                       "Prepared quantity estimates for projects worth ৳45 crore, within 3% of final cost.",
                       "Checked 200+ AutoCAD drawings a year before they went to site."]),
                     ("Site Engineer", "Delta Construction", "Narayanganj", "Feb 2020", "Feb 2022",
                      ["Supervised a 60-worker site for 18 months with no lost-time accidents.",
                       "Cut concrete waste by 12% by planning pours with the batching plant."])],
                    [("B.Sc. in Civil Engineering", "Bangladesh University of Engineering and Technology (BUET)",
                      "Dhaka", "2015", "2019", "CGPA 3.48 / 4.00")],
                    [("Design", ["ETABS", "SAFE", "AutoCAD", "BNBC 2020"]), ("Site", ["Site supervision", "Quantity estimation", "Safety planning"])]),
    },
    {
        "slug": "nurse-resume", "title": "Nurse resume example", "role": "Registered nurse",
        "template": "minimal",
        "intro": "A registered nurse in critical care, with patient load, procedures and training in plain terms.",
        "tips": ["Give your registration body and number status (never the number itself on a public CV).",
                 "Name the wards and the patient ratio you work with.",
                 "List certifications such as BLS (Basic Life Support) with dates."],
        "keywords": ["Patient care", "ICU", "BLS", "Medication administration", "Infection control", "Documentation"],
        "doc": _doc("Farhana Begum", "Registered Nurse, Critical Care",
                    "Registered nurse with 5 years in adult intensive care. Calm under pressure and careful with "
                    "records, I also train new nurses on our unit.",
                    [("Senior Staff Nurse, ICU", "Lakeview Hospital", "Dhaka", "Jan 2022", "Present",
                      ["Care for 2 ventilated patients per shift in a 20-bed adult ICU.",
                       "Trained 18 new nurses on infection control and the unit's medication checks.",
                       "Helped bring central-line infections on the unit down by a third in one year."]),
                     ("Staff Nurse", "City General Hospital", "Dhaka", "Jan 2020", "Dec 2021",
                      ["Worked in medicine and surgical wards with up to 8 patients per shift."])],
                    [("B.Sc. in Nursing", "College of Nursing, Mohakhali", "Dhaka", "2015", "2019", ""),
                     ("Registration", "Bangladesh Nursing and Midwifery Council", "Dhaka", "2019", "", "Registered nurse")],
                    [("Clinical", ["ICU care", "Ventilator management", "Medication administration", "Infection control"]),
                     ("Certifications", ["BLS (2025)", "ACLS (2024)"])]),
    },
    {
        "slug": "research-assistant-resume", "title": "Research assistant resume example", "role": "Research assistant",
        "template": "modern",
        "intro": "A research assistant moving between academia and industry: methods, tools and publications on a "
                 "short resume, not a long CV.",
        "tips": ["Name the methods and tools, then what the research found or produced.",
                 "Keep publications to the two or three most relevant.",
                 "Use the academic CV instead when applying for a Ph.D."],
        "keywords": ["Research design", "R", "Python", "Survey", "Data collection", "Literature review", "Report writing"],
        "doc": _doc("Imran Hossain", "Research Assistant",
                    "Research assistant with 2 years on public health and development projects. I design surveys, "
                    "analyse data in R and Python and write reports people can act on.",
                    [("Research Assistant", "Centre for Health Research", "Dhaka", "Jul 2023", "Present",
                      ["Designed and ran a household survey of 1,200 families in 4 districts.",
                       "Cleaned and analysed survey data in R; results shaped a district nutrition plan.",
                       "Co-wrote 2 policy briefs and 1 journal article under review."]),
                     ("Research Intern", "Bay Policy Lab", "Dhaka", "Jan 2023", "Jun 2023",
                      ["Wrote a literature review of 60 papers on mobile money and household income."])],
                    [("M.S. in Economics", "Jahangirnagar University", "Savar", "2021", "2022", "CGPA 3.70 / 4.00")],
                    [("Methods", ["Survey design", "Regression", "Impact evaluation", "Literature review"]),
                     ("Tools", ["R", "Python", "Stata", "KoboToolbox"])]),
    },
    {
        "slug": "phd-application-cv", "title": "Ph.D. application CV example", "role": "Ph.D. applicant",
        "template": "academic", "doc_type": "academic",
        "intro": "An academic CV for Ph.D. applications: research interests first, then publications grouped by "
                 "type and numbered, with the applicant's name in bold.",
        "tips": ["Open with research interests that match the programme in two or three lines.",
                 "Group publications by type and mark your own name.",
                 "List teaching, talks and awards even if they are small."],
        "keywords": ["Research interests", "Publications", "Conference", "Teaching assistant", "Awards", "References"],
        "doc": copy.deepcopy(ACADEMIC_SAMPLE),
    },
]

BY_SLUG = {e["slug"]: e for e in EXAMPLES}
