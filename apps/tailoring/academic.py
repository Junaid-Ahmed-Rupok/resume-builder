"""Tailor an academic CV to a program page or a professor's research description.

Plain Python, like the job engine: find the research topics the text stresses,
check where the CV already shows them, and say which sections to strengthen.
It never writes new content; it only points at what is there and what is missing.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

MAX_PROGRAM_CHARS = 20_000

# Multi-word research topics we always recognise (lower case). Expandable.
RESEARCH_TERMS = """
machine learning; deep learning; reinforcement learning; representation learning; transfer learning;
federated learning; causal inference; causal machine learning; natural language processing; computer vision;
speech recognition; information retrieval; recommender systems; human-computer interaction; data mining;
graph neural networks; large language models; generative models; probabilistic modeling; bayesian inference;
statistical learning; optimization; robotics; distributed systems; computer networks; cybersecurity;
cryptography; software engineering; programming languages; formal methods; computer architecture;
embedded systems; internet of things; edge computing; cloud computing; high performance computing;
quantum computing; bioinformatics; computational biology; genomics; proteomics; neuroscience;
medical imaging; health informatics; public health; epidemiology; global health; mental health;
climate change; remote sensing; hydrology; environmental science; renewable energy; power systems;
signal processing; image processing; control systems; wireless communication; vlsi; materials science;
nanotechnology; development economics; labor economics; econometrics; behavioral economics; public policy;
education policy; social networks; computational social science; fairness; algorithmic fairness;
interpretability; explainable ai; uncertainty quantification; robustness; distribution shift; privacy;
differential privacy; time series; survival analysis; clinical trials; precision medicine; drug discovery;
low-resource languages; bangla nlp; multilingual nlp; question answering; machine translation;
knowledge graphs; databases; algorithms; theory of computation; game theory; operations research;
supply chain; urban planning; transportation; disaster management; flood forecasting; agriculture;
food security; water resources; structural engineering; fluid dynamics; computational physics
"""
_TERMS = sorted({t.strip() for t in RESEARCH_TERMS.replace("\n", " ").split(";") if t.strip()},
                key=len, reverse=True)

STOP = set("""
a about above across after again against all also am an and any are as at be because been before being below
between both but by can could did do does doing done during each either etc few for from further had has have
having he her here hers him his how i if in into is it its itself just may me might more most must my no nor not
now of off on once only or other our ours out over own per same she should so some such than that the their them
then there these they this those through to too under until up upon us very via was we were what when where
which while who whom why will with within without would you your yours
applicant applicants application applications apply area areas based candidate candidates center centre
city collaborate collaboration contact course courses current currently department dept develop developing
email faculty fellow fellowship focus focuses focused funding graduate group groups help including interest
interested interests join lab laboratory lead member members methods new opportunities opportunity phd ph
position positions postdoc postdoctoral prof professor program programme programs project projects publications
recent recently research researcher researchers school science sciences student students study studies team
topics university various welcome well work working works year years using use used approaches approach
problems problem related strong skills experience background including include includes particular particularly
especially www http https com edu org page website
""".split())

_WORD = re.compile(r"[a-zA-Z][a-zA-Z\-]+|[ঀ-৿]+")


def _words(text: str) -> list[str]:
    return [w.lower().strip("-") for w in _WORD.findall(text)]


@dataclass
class Topic:
    label: str
    weight: float
    found_in: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        return "matched" if self.found_in else "missing"


@dataclass
class ProgramMatch:
    score: int
    topics: list[Topic]
    advice: list[str]
    top_publications: list[dict]


class ProgramTooLongError(ValueError):
    def __init__(self, length: int, limit: int):
        super().__init__(f"{length} > {limit}")
        self.length, self.limit = length, limit


def extract_topics(text: str, limit: int = 15) -> list[tuple[str, float]]:
    if len(text) > MAX_PROGRAM_CHARS:
        raise ProgramTooLongError(len(text), MAX_PROGRAM_CHARS)
    low = " " + " ".join(_words(text)) + " "
    scores: Counter[str] = Counter()
    used = low
    for term in _TERMS:
        n = used.count(f" {term} ")
        if n:
            scores[term] += 3 + n
            used = used.replace(f" {term} ", " | ")
    words = [w for w in used.split() if w != "|"]
    # Two- and three-word phrases with no stop word at either end, seen at least twice.
    for size in (3, 2):
        grams = Counter(" ".join(words[i:i + size]) for i in range(len(words) - size + 1)
                        if words[i] not in STOP and words[i + size - 1] not in STOP
                        and all(len(w) > 2 for w in words[i:i + size]) and "|" not in words[i:i + size])
        for g, n in grams.items():
            if n >= 2 and not any(g in s for s in scores):
                scores[g] += 1.5 * n
    singles = Counter(w for w in words if w not in STOP and len(w) > 3)
    for w, n in singles.items():
        if n >= 2 and not any(w in s.split() for s in scores):
            scores[w] += n * 0.8
    return [(t, round(s, 2)) for t, s in scores.most_common(limit)]


def _sections(doc: dict) -> dict[str, str]:
    def join(items, *keys):
        return " ".join(" ".join(str(i.get(k, "")) for k in keys) if isinstance(i, dict) else str(i)
                        for i in items or [])

    b = doc.get("basics") or {}
    return {
        "Research interests": " ".join(doc.get("research_interests") or []) + " " + b.get("headline", ""),
        "Publications": join(doc.get("publications"), "title", "venue"),
        "Education": join(doc.get("education"), "degree", "details"),
        "Appointments": join(doc.get("appointments"), "role", "org"),
        "Presentations": join(doc.get("presentations"), "title", "where"),
        "Grants and funding": join(doc.get("grants"), "title", "funder"),
        "Teaching": join(doc.get("teaching"), "course"),
        "Skills": join(doc.get("skills"), "group", "items"),
    }


def _contains(text: str, topic: str) -> bool:
    low = " " + " ".join(_words(text)) + " "
    if f" {topic} " in low:
        return True
    # "neural network" also matches "neural networks"; every word of the topic present counts for 3+ words.
    parts = topic.split()
    stems = [p[:-1] if p.endswith("s") and len(p) > 4 else p for p in parts]
    return all(f" {s}" in low for s in stems) and len(parts) >= 2 and \
        bool(re.search(r"\b" + r"\w*\s+".join(map(re.escape, stems)), low))


def match_program(text: str, doc: dict) -> ProgramMatch:
    found = extract_topics(text)
    sections = _sections(doc)
    topics = [Topic(label=t, weight=w, found_in=[name for name, body in sections.items() if _contains(body, t)])
              for t, w in found]
    total = sum(t.weight for t in topics) or 1
    score = round(100 * sum(t.weight for t in topics if t.found_in) / total)

    pubs = doc.get("publications") or []
    ranked = []
    for i, p in enumerate(pubs):
        body = f"{p.get('title', '')} {p.get('venue', '')}"
        hits = [t.label for t in topics if _contains(body, t.label)]
        if hits:
            ranked.append({"index": i, "title": p.get("title", ""), "hits": hits})
    ranked.sort(key=lambda r: (-len(r["hits"]), r["index"]))

    advice: list[str] = []
    missing = [t.label for t in topics if not t.found_in]
    in_interests = {t.label for t in topics if "Research interests" in t.found_in}
    elsewhere = [t.label for t in topics if t.found_in and t.label not in in_interests]
    if elsewhere:
        advice.append("Research interests: your CV shows " + ", ".join(elsewhere[:4]) +
                      " elsewhere. Name them in your research interests so a reader sees the fit at once.")
    if ranked:
        advice.append(f"Publications: {len(ranked)} of yours touch this group's topics. Put them first in each "
                      "publication group, and mention the strongest one in your statement of purpose.")
    elif pubs:
        advice.append("Publications: none of your titles mention this group's topics. If a project or talk does, "
                      "list it under Presentations, or describe the link in your statement of purpose.")
    if missing:
        advice.append("Not on your CV yet: " + ", ".join(missing[:6]) +
                      ". Add one only if you have really worked on it, for example in a course project or thesis.")
    if not any(t.found_in for t in topics if "Skills" in t.found_in) and any(
            t.label in ("machine learning", "deep learning", "statistical learning") for t in topics):
        advice.append("Skills: list the methods and tools you used in your research, not only languages.")
    return ProgramMatch(score=score, topics=topics, advice=advice, top_publications=ranked[:5])
