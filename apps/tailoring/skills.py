"""Curated skills dictionary for the tailoring engine.

Each entry has a display label, a category, a group (skills in the same group
are "siblings": Power BI and Tableau, PostgreSQL and MySQL), aliases, and
optional evidence stems: words that show the skill without naming it
("dashboard" shows data visualisation). Evidence lets the engine suggest the job
post's wording for something the person already did, which is honest, instead
of adding a claim.

More terms can be added in the Django admin (SkillTerm); they are merged in by
`get_dictionary()`.

Case-sensitive aliases (`cs`) are for names that are also ordinary words
("R", "Go", "Excel", "React", "Swift"). They match only as written, and the
ones marked `listy` also need a list neighbour (a comma, slash, bracket, "and"
or "or") so "Go to market" or "R&D" don't count.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable, Iterable

from .text import phrase_key


@dataclass(frozen=True)
class Skill:
    term: str                       # canonical id, e.g. "postgresql"
    label: str                      # display form
    category: str                   # skill | tool | soft | domain | qualification
    group: str                      # siblings share a group
    aliases: tuple[str, ...] = ()
    cs: tuple[str, ...] = ()        # case-sensitive aliases
    listy: bool = False             # cs aliases need a list neighbour
    evidence: tuple[str, ...] = ()  # lower-case stems that show the skill


def S(label, category, group, *aliases, cs=(), listy=False, evidence=(), term=None):
    term = term or "-".join(phrase_key(label)) or label.lower()
    return Skill(term, label, category, group, tuple(aliases), tuple(cs), listy, tuple(evidence))


T, K, SO, D, Q = "tool", "skill", "soft", "domain", "qualification"

BUILTIN: list[Skill] = [
    # --- Programming languages -------------------------------------------------
    S("Python", K, "lang", "python3"),
    S("Java", K, "lang", cs=("Java",)),
    S("JavaScript", K, "lang", "js", "ecmascript", "es6"),
    S("TypeScript", K, "lang", "ts"),
    S("C++", K, "lang", "cpp"),
    S("C#", K, "lang", "csharp", "c sharp"),
    S("C", K, "lang", cs=("C",), listy=True, term="c-lang"),
    S("Go", K, "lang", "golang", "go language", cs=("Go",), listy=True, term="go-lang"),
    S("Rust", K, "lang", cs=("Rust",)),
    S("Ruby", K, "lang", cs=("Ruby",)),
    S("PHP", K, "lang"),
    S("Kotlin", K, "lang"),
    S("Swift", K, "lang", cs=("Swift",), term="swift-lang"),
    S("Scala", K, "lang"),
    S("R", K, "lang", "r programming", "r language", "rstudio", "r studio", cs=("R",), listy=True, term="r-lang"),
    S("MATLAB", K, "lang"),
    S("SQL", K, "db", "structured query language", "t-sql", "tsql", "pl/sql", "plsql"),
    S("NoSQL", K, "db"),
    S("Bash", K, "lang", "shell scripting", "bash scripting", "shell script"),
    S("HTML", K, "frontend", "html5"),
    S("CSS", K, "frontend", "css3"),
    S("Sass", T, "frontend", "scss"),
    # --- Databases -------------------------------------------------------------
    S("PostgreSQL", T, "db", "postgres", "psql"),
    S("MySQL", T, "db"),
    S("SQLite", T, "db"),
    S("SQL Server", T, "db", "mssql", "ms sql", "microsoft sql server"),
    S("Oracle Database", T, "db", "oracle db", "oracle sql"),
    S("MongoDB", T, "db", "mongo"),
    S("Redis", T, "db"),
    S("Elasticsearch", T, "db", "elastic search"),
    S("DynamoDB", T, "db"),
    # --- Frontend / mobile -----------------------------------------------------
    S("React", T, "frontend", "react.js", "reactjs", cs=("React",)),
    S("React Native", T, "mobile"),
    S("Next.js", T, "frontend", "nextjs"),
    S("Vue.js", T, "frontend", "vue", "vuejs"),
    S("Angular", T, "frontend", "angularjs", cs=("Angular",)),
    S("Svelte", T, "frontend"),
    S("Tailwind CSS", T, "frontend", "tailwind"),
    S("Bootstrap", T, "frontend"),
    S("Redux", T, "frontend"),
    S("Responsive design", K, "frontend", "mobile first", "mobile-first design", evidence=("responsive",)),
    S("Web accessibility", K, "frontend", "accessibility", "a11y", "wcag"),
    S("Android", T, "mobile"),
    S("iOS", T, "mobile"),
    S("Flutter", T, "mobile", "dart"),
    S("Firebase", T, "mobile"),
    # --- Backend ---------------------------------------------------------------
    S("Node.js", T, "backend", "nodejs", "node"),
    S("Express.js", T, "backend", "expressjs"),
    S("Django", T, "backend", "django rest framework", "drf"),
    S("Flask", T, "backend"),
    S("FastAPI", T, "backend"),
    S("Spring Boot", T, "backend", "spring", cs=("Spring",)),
    S(".NET", T, "backend", "dotnet", "asp.net", "asp.net core", ".net core"),
    S("Laravel", T, "backend"),
    S("Ruby on Rails", T, "backend", "rails"),
    S("REST APIs", K, "backend", "rest api", "restful api", "restful apis", "rest", "restful", "rest services",
      evidence=("api", "endpoint")),
    S("GraphQL", T, "backend"),
    S("gRPC", T, "backend"),
    S("Microservices", K, "backend", "microservice", "micro services"),
    S("System design", K, "backend", "software architecture"),
    S("Distributed systems", K, "backend"),
    S("Data structures and algorithms", K, "cs", "data structures", "algorithms", "dsa"),
    S("Object-oriented programming", K, "cs", "oop", "object oriented programming", "object oriented design"),
    S("Kafka", T, "data_eng", "apache kafka"),
    S("RabbitMQ", T, "backend"),
    S("Celery", T, "backend"),
    # --- Cloud / DevOps --------------------------------------------------------
    S("AWS", T, "cloud", "amazon web services", "ec2", "s3", "aws lambda"),
    S("Azure", T, "cloud", "microsoft azure"),
    S("Google Cloud", T, "cloud", "gcp", "google cloud platform"),
    S("Docker", T, "containers", "containers", "containerization", "containerisation"),
    S("Kubernetes", T, "containers", "k8s"),
    S("Terraform", T, "iac", "infrastructure as code", "iac"),
    S("Ansible", T, "iac"),
    S("CI/CD", K, "ci", "ci cd", "continuous integration", "continuous delivery", "continuous deployment",
      evidence=("pipeline",)),
    S("GitHub Actions", T, "ci"),
    S("Jenkins", T, "ci"),
    S("Git", T, "vcs", "github", "gitlab", "bitbucket", "version control"),
    S("Linux", T, "os", "unix", "ubuntu"),
    S("Monitoring", K, "observability", "observability", "prometheus", "grafana"),
    S("Cloud computing", K, "cloud", "cloud"),
    S("Serverless", K, "cloud"),
    # --- Testing / quality -----------------------------------------------------
    S("Unit testing", K, "testing", "unit tests", "automated testing", "test automation", "automated tests",
      evidence=("tests", "test coverage")),
    S("Test-driven development", K, "testing", "tdd"),
    S("pytest", T, "testing"),
    S("Jest", T, "testing", cs=("Jest",)),
    S("Selenium", T, "testing"),
    S("Cypress", T, "testing"),
    S("Code review", K, "testing", "code reviews", evidence=("reviewed",)),
    S("Cybersecurity", K, "security", "information security", "infosec", "security", "owasp"),
    S("Penetration testing", K, "security", "pen testing", "pentesting"),
    S("Networking", K, "security", "tcp/ip", "tcp ip", "network administration"),
    # --- Data ------------------------------------------------------------------
    S("Data analysis", K, "analysis", "data analytics", "analytics", "analyse data", "analyze data",
      evidence=("analysed", "analyzed", "analysis")),
    S("Data visualization", K, "viz", "data visualisation", "visualization", "visualisation", "dashboards", "dashboard",
      "dashboarding", evidence=("chart", "report")),
    S("Power BI", T, "viz", "powerbi", "power bi desktop", "dax"),
    S("Tableau", T, "viz"),
    S("Looker", T, "viz", "looker studio", "google data studio", "data studio"),
    S("Matplotlib", T, "viz"),
    S("Seaborn", T, "viz"),
    S("Plotly", T, "viz"),
    S("Microsoft Excel", T, "office", "ms excel", "excel spreadsheets", "advanced excel", "pivot tables", "pivot table",
      "vlookup", "xlookup", cs=("Excel",)),
    S("Google Sheets", T, "office", "spreadsheets", "spreadsheet"),
    S("Statistics", K, "stats", "statistical analysis", "statistical", "inferential statistics", "hypothesis testing"),
    S("A/B testing", K, "stats", "ab testing", "split testing", "experimentation", "a b tests"),
    S("Regression", K, "stats", "regression analysis", "linear regression", "logistic regression"),
    S("Time series", K, "stats", "time series analysis", "forecasting models"),
    S("Data cleaning", K, "analysis", "data cleansing", "data wrangling", "data preparation", "data quality",
      evidence=("clean", "deduplicat", "validat")),
    S("pandas", T, "py_data"),
    S("NumPy", T, "py_data"),
    S("scikit-learn", T, "ml", "sklearn", "scikit learn"),
    S("TensorFlow", T, "ml"),
    S("PyTorch", T, "ml", "torch"),
    S("Keras", T, "ml"),
    S("Machine learning", K, "ml", "ml", "machine learning models", "predictive modeling", "predictive modelling"),
    S("Deep learning", K, "ml", "neural networks", "neural network"),
    S("Natural language processing", K, "ml", "nlp"),
    S("Computer vision", K, "ml"),
    S("Large language models", K, "ml", "llm", "llms", "generative ai", "genai"),
    S("MLOps", K, "ml", "model deployment"),
    S("ETL", K, "data_eng", "data pipelines", "data pipeline", "etl pipelines", evidence=("pipeline",)),
    S("Data warehousing", K, "data_eng", "data warehouse", "data warehouses"),
    S("Data modeling", K, "data_eng", "data modelling", "dimensional modeling", "star schema"),
    S("Apache Spark", T, "data_eng", "spark", "pyspark"),
    S("Airflow", T, "data_eng", "apache airflow"),
    S("dbt", T, "data_eng", cs=("dbt",)),
    S("Snowflake", T, "data_eng", cs=("Snowflake",)),
    S("BigQuery", T, "data_eng", "google bigquery"),
    S("Redshift", T, "data_eng", "amazon redshift"),
    S("Databricks", T, "data_eng"),
    S("Hadoop", T, "data_eng"),
    S("Web scraping", K, "data_eng", "scraping", "beautifulsoup", "scrapy"),
    S("SPSS", T, "stats", "ibm spss"),
    S("Stata", T, "stats"),
    # --- Design / product ------------------------------------------------------
    S("Figma", T, "design"),
    S("UX design", K, "design", "user experience", "ux", "ux/ui", "ui/ux"),
    S("UI design", K, "design", "user interface design", "ui"),
    S("Wireframing", K, "design", "wireframes", "prototyping", "prototypes"),
    S("User research", K, "design", "usability testing", "user interviews"),
    S("Product management", K, "product", "product roadmap", "roadmap", "product strategy"),
    S("Adobe Photoshop", T, "design", "photoshop"),
    S("Adobe Illustrator", T, "design", "illustrator"),
    S("Canva", T, "design"),
    # --- Ways of working -------------------------------------------------------
    S("Agile", K, "pm", "agile methodology", "agile methodologies"),
    S("Scrum", K, "pm", "sprint planning", "scrum master"),
    S("Kanban", K, "pm"),
    S("Jira", T, "pm", cs=("Jira", "JIRA")),
    S("Confluence", T, "pm"),
    S("Project management", K, "pm", "project planning", "managing projects",
      evidence=("delivered the project", "project lead", "led the project", "on schedule", "on time")),
    S("Documentation", K, "pm", "technical documentation", "technical writing", evidence=("documented", "document")),
    S("Process improvement", K, "ops", "continuous improvement", "process optimization", "process optimisation",
      evidence=("streamlin", "cutting", "reduced", "improved", "saving")),
    S("Automation", K, "ops", "process automation", "workflow automation", evidence=("automat",)),
    S("Lean", K, "ops", "lean manufacturing", cs=("Lean",)),
    S("Six Sigma", K, "ops", "lean six sigma"),
    S("KPI reporting", K, "ops", "kpi", "kpis", "key performance indicators", "metrics", evidence=("kpi",)),
    S("OKRs", K, "ops", "okr", "objectives and key results"),
    S("Risk management", K, "ops", "risk assessment", "risk analysis"),
    S("Compliance", K, "ops", "regulatory compliance"),
    S("Change management", K, "ops"),
    S("Strategic planning", K, "ops", "strategy", "business strategy"),
    S("Operations management", K, "ops", "operations manager", "business operations"),
    # --- Business, finance, marketing, sales, HR ------------------------------
    S("Financial analysis", K, "finance", "financial reporting", "financial statements"),
    S("Financial modeling", K, "finance", "financial modelling"),
    S("Budgeting", K, "finance", "budget management", "budgets", "budget planning"),
    S("Forecasting", K, "finance", "financial forecasting", "demand forecasting"),
    S("Accounting", K, "finance", "accounts", "bookkeeping", "general ledger", "accounts payable", "accounts receivable",
      "reconciliation", "reconciliations", "bank reconciliation"),
    S("Auditing", K, "finance", "audit", "internal audit", "audits"),
    S("Taxation", K, "finance", "tax", "vat", "income tax", "tax returns"),
    S("IFRS", K, "finance", "international financial reporting standards"),
    S("GAAP", K, "finance"),
    S("Payroll", K, "hr", "payroll processing"),
    S("QuickBooks", T, "finance"),
    S("Tally", T, "finance", "tally erp", cs=("Tally",)),
    S("SAP", T, "erp", "sap erp", "sap s/4hana"),
    S("ERP systems", T, "erp", "erp"),
    S("CRM", T, "sales", "customer relationship management"),
    S("Salesforce", T, "sales"),
    S("HubSpot", T, "marketing"),
    S("Digital marketing", K, "marketing", "online marketing", "performance marketing"),
    S("SEO", K, "marketing", "search engine optimization", "search engine optimisation"),
    S("SEM", K, "marketing", "search engine marketing", "ppc", "pay per click", "paid search"),
    S("Google Analytics", T, "marketing", "ga4", "google analytics 4"),
    S("Google Ads", T, "marketing", "adwords", "google adwords"),
    S("Meta Ads", T, "marketing", "facebook ads", "facebook ads manager", "meta ads manager", "instagram ads"),
    S("Social media marketing", K, "marketing", "social media", "social media management", "smm"),
    S("Content marketing", K, "marketing", "content strategy", "content creation"),
    S("Email marketing", K, "marketing", "mailchimp", "email campaigns"),
    S("Copywriting", K, "marketing", "copy writing"),
    S("Market research", K, "marketing", "market analysis", "competitor analysis", "competitive analysis"),
    S("Brand management", K, "marketing", "branding"),
    S("Campaign management", K, "marketing", "campaigns", "campaign", evidence=("campaign",)),
    S("Business development", K, "sales", "biz dev", "new business"),
    S("Sales experience", D, "sales", "b2b sales", "b2c sales", "field sales", "direct sales", "sales targets",
      "selling", term="sales"),
    S("Lead generation", K, "sales", "prospecting"),
    S("Account management", K, "sales", "key account management", "client management"),
    S("Negotiation", SO, "sales", "negotiating", "negotiate", evidence=("negotiat",)),
    S("Customer service", K, "service", "customer support", "client service", "customer care", "customer experience",
      evidence=("customer", "client")),
    S("Recruitment", K, "hr", "recruiting", "talent acquisition", "sourcing candidates"),
    S("Onboarding", K, "hr", "employee onboarding"),
    S("Performance management", K, "hr", "performance reviews", "performance appraisal"),
    S("Employee relations", K, "hr"),
    S("HRIS", T, "hr", "workday", "bamboohr"),
    S("Training and development", K, "hr", "learning and development", "l&d", "staff training",
      evidence=("trained", "training")),
    S("Supply chain management", K, "supply", "supply chain", "scm"),
    S("Procurement", K, "supply", "purchasing", "sourcing", "vendor sourcing"),
    S("Inventory management", K, "supply", "inventory control", "stock management", "inventory",
      evidence=("stock",)),
    S("Logistics", K, "supply", "shipping", "freight", "distribution", evidence=("shipment", "deliver")),
    S("Vendor management", K, "supply", "supplier management", "supplier relationships", "vendor relationships",
      "vendor relations", "supplier relations", evidence=("supplier", "vendor")),
    S("Import and export", K, "supply", "import export", "letter of credit", "customs clearance"),
    S("Merchandising", K, "supply", "merchandiser", "garments merchandising"),
    S("Quality control", K, "supply", "quality assurance", "qc", "qa"),
    # --- Office tools ----------------------------------------------------------
    S("Microsoft Office", T, "office", "ms office", "microsoft office suite", "office 365", "microsoft 365"),
    S("Microsoft Word", T, "office", "ms word"),
    S("PowerPoint", T, "office", "ms powerpoint", "microsoft powerpoint"),
    S("Google Workspace", T, "office", "g suite", "gsuite", "google docs"),
    S("Data entry", K, "office", "typing"),
    S("Report writing", K, "office", "reporting", "reports", evidence=("report",)),
    # --- Healthcare ------------------------------------------------------------
    S("Patient care", K, "clinical", "patient-centred care", "patient centered care", "direct patient care",
      evidence=("patient",)),
    S("Electronic health records", T, "clinical", "ehr", "emr", "electronic medical records", "epic", "cerner",
      evidence=("charted", "charting")),
    S("Vital signs", K, "clinical", "vitals"),
    S("Medication administration", K, "clinical", "administering medication", "administer medications",
      "medication management", evidence=("medication",)),
    S("Triage", K, "clinical"),
    S("Infection control", K, "clinical", "infection prevention"),
    S("Wound care", K, "clinical"),
    S("BLS", Q, "clinical", "basic life support"),
    S("ACLS", Q, "clinical", "advanced cardiac life support"),
    S("CPR", Q, "clinical", "cpr certified", "cpr certification"),
    S("Registered Nurse", Q, "clinical", "rn", "rn license", "registered nurse license", "bnmc registration"),
    S("Nursing", K, "clinical", "nursing care"),
    S("Care planning", K, "clinical", "care plans", "care plan"),
    S("Clinical documentation", K, "clinical", "patient documentation", evidence=("documented",)),
    S("HIPAA", K, "clinical", "patient confidentiality"),
    S("Medical coding", K, "clinical", "icd-10", "icd 10", "cpt coding", "medical billing"),
    S("Phlebotomy", K, "clinical", "venipuncture"),
    S("Clinical research", K, "clinical", "clinical trials", "good clinical practice"),
    S("Telehealth", K, "clinical", "telemedicine"),
    S("Pharmacy", D, "clinical", "pharmacist", "dispensing"),
    S("Public health", D, "clinical", "epidemiology"),
    # --- Education -------------------------------------------------------------
    S("Lesson planning", K, "teaching", "lesson plans", "lesson plan", "planning lessons",
      evidence=("lessons", "lesson")),
    S("Curriculum development", K, "teaching", "curriculum design", "curriculum"),
    S("Classroom management", K, "teaching", "behaviour management", "behavior management"),
    S("Differentiated instruction", K, "teaching", "differentiation", "differentiated learning"),
    S("Student assessment", K, "teaching", "assessment", "assessments", "formative assessment", "summative assessment",
      "grading", "marking", evidence=("exam", "test results", "graded")),
    S("Student engagement", K, "teaching", "engaging students", evidence=("engag",)),
    S("Special education", K, "teaching", "sen", "special educational needs", "iep", "ieps", "inclusive education"),
    S("Educational technology", K, "teaching", "edtech", "ed tech"),
    S("Learning management systems", T, "teaching", "lms", "moodle", "google classroom", "canvas lms", "blackboard"),
    S("Instructional design", K, "teaching", "e-learning", "elearning", "online learning", "course design"),
    S("Tutoring", K, "teaching", "tutor", "mentoring students"),
    S("Parent communication", K, "teaching", "parent engagement", "parents", "parent-teacher meetings",
      evidence=("parent",)),
    S("STEM education", K, "teaching", "stem"),
    S("Early childhood education", K, "teaching", "early years", "eyfs"),
    S("English language teaching", K, "teaching", "esl", "efl", "elt", "tesol", "tefl", "celta"),
    S("Cambridge curriculum", K, "teaching", "igcse", "o level", "a level", "cambridge international",
      "edexcel", "english medium"),
    # --- Soft skills -----------------------------------------------------------
    S("Communication", SO, "soft", "communication skills", "written communication", "verbal communication",
      "written and verbal communication", "communicate", evidence=("presented", "explained", "presentations", "wrote report", "written report")),
    S("Stakeholder management", SO, "soft", "stakeholder communication", "stakeholders", "stakeholder engagement",
      evidence=("managers", "senior management", "stakeholder", "leadership team", "presented")),
    S("Teamwork", SO, "soft", "team player", "collaboration", "collaborative", "cross-functional",
      "cross functional teams", evidence=("worked with", "collaborat", "partnered", "team")),
    S("Leadership", SO, "soft", "team leadership", "leading teams", "people management",
      evidence=("led ", "managed a team", "mentored", "supervised", "coached")),
    S("Problem solving", SO, "soft", "problem-solving skills", "problem solving skills", "troubleshooting",
      evidence=("solved", "resolved", "fixed", "flagged")),
    S("Attention to detail", SO, "soft", "detail oriented", "detail-oriented", "accuracy", evidence=("accura",)),
    S("Time management", SO, "soft", "prioritization", "prioritisation", "meet deadlines", "deadlines",
      evidence=("deadline", "on time")),
    S("Critical thinking", SO, "soft", "analytical skills", "analytical thinking"),
    S("Presentation skills", SO, "soft", "presentations", "public speaking", evidence=("presented",)),
    S("Mentoring", SO, "soft", "coaching", "mentorship", "mentor", evidence=("mentored", "coached", "trained")),
    S("Adaptability", SO, "soft", "flexibility", "adaptable", "fast-paced environment"),
    # --- Languages & qualifications -------------------------------------------
    S("English", D, "language", "english language", "fluent english", "english proficiency", cs=("English",)),
    S("Bangla", D, "language", "bengali", cs=("Bangla",)),
    S("Bachelor's degree", Q, "degree", "bachelor s degree", "bachelors degree", "bachelor degree", "bachelor's",
      "undergraduate degree", "bsc", "b.sc", "bba", "ba", "bs", "b.ed", "bed"),
    S("Master's degree", Q, "degree", "master s degree", "masters degree", "master degree", "master's",
      "msc", "m.sc", "ma", "ms", "m.ed", "postgraduate degree"),
    S("MBA", Q, "degree", "master of business administration"),
    S("Ph.D.", Q, "degree", "phd", "ph.d", "doctorate", "doctoral degree"),
    S("CPA", Q, "cert", "certified public accountant"),
    S("ACCA", Q, "cert"),
    S("Chartered Accountant", Q, "cert", "chartered accountancy", "ca qualified", "ca (icab)", "icab"),
    S("CFA", Q, "cert"),
    S("PMP", Q, "cert", "project management professional"),
    S("IELTS", Q, "cert"),
]

# Short aliases that are also ordinary words or units ("200 ms", "a ba"). They
# count only when written with a capital letter (MS, BA, UX, REST, Node).
_NEEDS_CONTEXT = {"ba", "bs", "ma", "ms", "bed", "sen", "ui", "ux", "ts", "qa", "qc", "rest", "node"}


@dataclass
class Dictionary:
    skills: dict[str, Skill]
    lower: dict[tuple[str, ...], str]          # token tuple -> term
    cased: dict[tuple[str, ...], str]          # raw token tuple -> term (case-sensitive)
    context_only: set[tuple[str, ...]] = field(default_factory=set)
    max_len: int = 1


_extra_providers: list[Callable[[], Iterable[Skill]]] = []


def register_provider(fn: Callable[[], Iterable[Skill]]) -> None:
    """Let Django (or tests) add skills, e.g. from the SkillTerm admin table."""
    if fn not in _extra_providers:
        _extra_providers.append(fn)
    build_dictionary.cache_clear()


def _raw_key(phrase: str) -> tuple[str, ...]:
    from .text import normalise, tokenize
    return tuple(t.raw for t in tokenize(normalise(phrase)))


@lru_cache(maxsize=1)
def build_dictionary() -> Dictionary:
    skills: dict[str, Skill] = {}
    extras: list[Skill] = []
    for fn in _extra_providers:
        try:
            extras.extend(fn())
        except Exception:  # pragma: no cover - a broken admin row must not break tailoring
            continue
    for s in [*BUILTIN, *extras]:
        skills[s.term] = s
    lower: dict[tuple[str, ...], str] = {}
    cased: dict[tuple[str, ...], str] = {}
    context_only: set[tuple[str, ...]] = set()
    for s in skills.values():
        names = [s.label, *s.aliases] if not s.cs else list(s.aliases)
        if s.cs and s.label not in s.cs:
            # A label that isn't itself ambiguous ("Microsoft Excel") still matches in any case.
            names.append(s.label)
        for name in names:
            key = phrase_key(name)
            if not key:
                continue
            if len(key) == 1 and key[0] in _NEEDS_CONTEXT:
                context_only.add(key)
            lower.setdefault(key, s.term)
        for name in s.cs:
            cased[_raw_key(name)] = s.term
    max_len = max(len(k) for k in [*lower, *cased])
    return Dictionary(skills, lower, cased, context_only, max_len)


_REFRESH_SECONDS = 300
_built_at = 0.0


def get_dictionary() -> Dictionary:
    """The merged dictionary. Rebuilt every few minutes so admin changes reach
    every server process, not only the one that saved them."""
    global _built_at
    now = time.monotonic()
    if now - _built_at > _REFRESH_SECONDS:
        build_dictionary.cache_clear()
        _built_at = now
    return build_dictionary()


# Using the first shows the second: a bullet that names Django shows Python.
# Used to upgrade "listed only" to "shown", and to suggest naming the implied
# skill next to the tool that shows it ("Django (Python)").
IMPLIES: dict[str, tuple[str, ...]] = {
    "django": ("python",), "flask": ("python",), "fastapi": ("python",), "pandas": ("python",),
    "numpy": ("python",), "pytest": ("python", "unit-testing"), "celery": ("python",),
    "scikit-learn": ("python", "machine-learning"), "pytorch": ("python", "deep-learning", "machine-learning"),
    "tensorflow": ("python", "deep-learning", "machine-learning"), "keras": ("python", "deep-learning"),
    "react": ("javascript",), "next.js": ("react", "javascript"), "vue.js": ("javascript",),
    "angular": ("typescript",), "node.js": ("javascript",), "express.js": ("node.js", "javascript"),
    "react-native": ("react", "javascript"), "redux": ("react", "javascript"), "jest": ("unit-testing",),
    "laravel": ("php",), "ruby-on-rails": ("ruby",), "spring-boot": ("java",), "flutter": ("android", "ios"),
    "postgresql": ("sql",), "mysql": ("sql",), "sql-server": ("sql",), "sqlite": ("sql",),
    "oracle-database": ("sql",), "bigquery": ("sql",), "snowflake": ("sql",),
    "power-bi": ("data-visualization",), "tableau": ("data-visualization",), "looker": ("data-visualization",),
    "github-actions": ("ci-cd",), "jenkins": ("ci-cd",), "kubernetes": ("docker",),
    "google-ads": ("digital-marketing",), "meta-ads": ("digital-marketing", "social-media-marketing"),
    "seo": ("digital-marketing",), "tally": ("accounting",), "quickbooks": ("accounting",),
}
