"""Small fictional resumes used by the tailoring tests (schema_version 1)."""

DEV_RESUME = {
    "schema_version": 1, "doc_type": "industry", "lang": "en",
    "basics": {"name": "Tanvir Hasan", "headline": "Backend Developer",
               "summary": "Backend developer who likes boring, reliable systems."},
    "experience": [
        {"role": "Software Engineer", "company": "Shohoj Pay", "start": "2022", "end": "Present", "bullets": [
            "Built REST endpoints with Django and Postgres for an order system handling 50,000 orders a day.",
            "Wrote pytest suites that raised coverage from 40% to 85%.",
            "Set up Docker images and a CI pipeline on GitLab.",
            "Mentored two interns through their first production releases.",
        ]},
    ],
    "education": [{"degree": "B.Sc. in Computer Science and Engineering", "school": "BUET", "end": "2021"}],
    "skills": [{"group": "Backend", "items": ["Python", "Django", "PostgreSQL", "Redis", "Docker", "Linux", "AWS"]}],
}

NURSE_RESUME = {
    "schema_version": 1, "doc_type": "industry", "lang": "en",
    "basics": {"name": "Nusrat Jahan", "headline": "Staff Nurse"},
    "experience": [
        {"role": "Staff Nurse", "company": "City General Hospital", "bullets": [
            "Cared for 6 to 8 patients per shift on a 30-bed surgical ward.",
            "Recorded vitals every four hours and escalated warning signs to doctors.",
            "Gave medications and kept charts up to date in the hospital EMR.",
        ]},
    ],
    "education": [{"degree": "B.Sc. in Nursing", "school": "Dhaka Nursing College", "end": "2020"}],
    "skills": [{"group": "Clinical", "items": ["BLS", "Infection control", "Teamwork"]}],
    "languages": ["Bangla (native)", "English (fluent)"],
}

TEACHER_RESUME = {
    "schema_version": 1, "doc_type": "industry", "lang": "en",
    "basics": {"name": "Farhana Akter", "headline": "English Teacher"},
    "experience": [
        {"role": "English Teacher", "company": "Green Valley School", "bullets": [
            "Planned and taught weekly lessons for O Level English to classes of 35.",
            "Marked mock exams and gave written feedback to each student.",
            "Ran monthly parent meetings for Grade 9.",
        ]},
    ],
    "education": [{"degree": "BA in English", "school": "Jahangirnagar University"},
                  {"degree": "B.Ed", "school": "Government Teachers' Training College"}],
    "skills": [{"group": "Teaching", "items": ["Classroom management", "Google Classroom"]}],
}
