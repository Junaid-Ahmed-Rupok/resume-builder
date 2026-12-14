"""Cover letter starting points.

These fill in only what we know: your name and contact details, the job title,
the company, and skills the job post asks for that your resume already shows.
Everything else is a [bracketed prompt] for you to write, so a letter never
claims something you didn't say.
"""
from __future__ import annotations

STYLES = [
    ("direct", "Short and direct", "Three short paragraphs. Good for most jobs and for online forms."),
    ("story", "One example", "Opens with one result you're proud of. Good when you have a clear win."),
    ("change", "Career change", "Explains the move and links your past work to this job."),
]
STYLE_KEYS = {k for k, _, _ in STYLES}


def _skills_phrase(skills: list[str]) -> str:
    skills = [s for s in skills if s][:3]
    if not skills:
        return "[two or three skills from the job post that you really have]"
    if len(skills) == 1:
        return skills[0]
    return ", ".join(skills[:-1]) + " and " + skills[-1]


def draft(style: str, *, role: str, company: str, skills: list[str], doc: dict | None) -> dict:
    basics = (doc or {}).get("basics") or {}
    name = basics.get("name") or "[Your name]"
    role = role or "[job title]"
    company = company or "[company]"
    current = ""
    exp = (doc or {}).get("experience") or []
    if exp and exp[0].get("role"):
        current = exp[0]["role"] + (f" at {exp[0]['company']}" if exp[0].get("company") else "")
    current = current or "[your current or most recent role]"
    sk = _skills_phrase(skills)

    if style == "story":
        paras = [
            f"[One sentence about a result you're proud of, with a number if you have one.] That is the kind of work I "
            f"want to keep doing, and it's why I'm applying for the {role} role at {company}.",
            f"In my work as {current}, I have used {sk} every week. [Say what you did with them and what changed.]",
            f"[Why this company: something specific from their website, product or news, in your own words.]",
            f"I'd welcome the chance to talk about how I could help your team. Thank you for your time.",
        ]
    elif style == "change":
        paras = [
            f"I'm applying for the {role} role at {company}. After [number] years as {current}, I'm moving into "
            f"[the new field], and this role is the right next step.",
            f"The skills carry over: I have used {sk} in [where you used them]. [One example of work that matches "
            f"this job, with a result.]",
            f"To prepare, I have [a course, certificate or project, only if you did it].",
            f"Thank you for considering my application. I'd be glad to talk about it.",
        ]
    else:
        paras = [
            f"I'm writing to apply for the {role} role at {company}. I'm {current}, and I'd like to bring my "
            f"experience to your team.",
            f"Your job post asks for {sk}. [One sentence for each, saying where you used it and what came of it.]",
            f"[Why you want to work at {company}, in one or two sentences.] Thank you for your time; I'd welcome "
            f"the chance to talk.",
        ]
    contact = " · ".join(x for x in (basics.get("email"), basics.get("phone")) if x)
    return {"greeting": "Dear Hiring Manager,", "body": "\n\n".join(paras), "closing": "Kind regards,",
            "recipient": f"Hiring team\n{company}" if company != "[company]" else "", "name": name, "contact": contact}
