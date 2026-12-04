"""
Deterministic AI Output Grounding Checker (#982)
===============================================
Post-processes AI-generated text (summaries, bullet rewrites, cover letters)
to detect ungrounded skills, numeric/achievement claims, and employer names
that are missing from the student's resume (and target JD/company where applicable).

Key guarantees:
- Strictly deterministic: NEVER invokes any AI service.
- Uses normalized matching + canonical skill alias catalog (`data/skill_aliases.json`).
- Marks ungrounded claims visibly with "not found in your resume" instead of
  silently deleting user-facing content.
- Logs only aggregate counts for monitoring — NEVER logs or stores raw resume text,
  job descriptions, claim text, or user identifiers.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
from typing import Any, Dict, List, Optional, Set, Tuple

from utils.skill_alias_service import (
    _initialize_lookup_tables,
    get_canonical_skill,
    normalize_skill_token,
)

logger = logging.getLogger(__name__)

NOT_FOUND_NOTE = "not found in your resume"

_DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
_COMPANIES_PATH = os.path.join(_DATA_DIR, "companies.json")

_BASE_KNOWN_SKILLS: Tuple[str, ...] = (
    "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "C", "Go", "Golang",
    "Rust", "Ruby", "PHP", "Swift", "Kotlin", "SQL", "HTML", "HTML5", "CSS", "CSS3",
    "R", "Scala", "React", "React.js", "ReactJS", "Angular", "Vue", "Vue.js",
    "Node.js", "NodeJS", "Express", "Express.js", "Next.js", "Django", "Flask",
    "FastAPI", "Spring Boot", "Spring", "ASP.NET", ".NET", "Ruby on Rails",
    "Tailwind CSS", "Bootstrap", "jQuery", "GraphQL", "PostgreSQL", "Postgres",
    "MySQL", "MongoDB", "Redis", "SQLite", "Cassandra", "Elasticsearch",
    "DynamoDB", "Oracle", "Firebase", "Snowflake", "Neo4j", "AWS",
    "Amazon Web Services", "Azure", "Google Cloud", "GCP", "Docker",
    "Kubernetes", "K8s", "CI/CD", "Jenkins", "GitHub Actions", "GitLab CI",
    "Terraform", "Linux", "Unix", "Git", "GitHub", "Nginx", "Apache",
    "Ansible", "Kafka", "RabbitMQ", "Machine Learning", "Deep Learning",
    "Artificial Intelligence", "PyTorch", "TensorFlow", "Scikit-Learn",
    "Pandas", "NumPy", "NLP", "Natural Language Processing", "Computer Vision",
    "LLM", "LLMs", "LangChain", "OpenCV", "Tableau", "Power BI",
    "Data Structures", "Algorithms", "System Design", "REST APIs",
    "RESTful API", "Microservices", "Object-Oriented Programming", "OOP",
    "Unit Testing", "TDD", "Agile", "Scrum", "Cybersecurity", "Networking",
    "Spark", "Apache Spark", "Hadoop", "Snowflake", "Pytest", "Jest",
    "Webpack", "RTOS", "Figma", "Prometheus", "Grafana",
)

_KNOWN_EMPLOYERS_SEED: Tuple[str, ...] = (
    "Google", "Amazon", "Microsoft", "Meta", "Facebook", "Apple", "Netflix",
    "Uber", "Airbnb", "Flipkart", "Razorpay", "Goldman Sachs", "JPMorgan",
    "Morgan Stanley", "TCS", "Infosys", "Wipro", "Accenture", "Cognizant",
    "Capgemini", "Oracle", "Adobe", "Salesforce", "Nvidia", "OpenAI",
    "Anthropic", "Stripe", "Atlassian", "Swiggy", "Zomato", "IBM", "Cisco",
    "Qualcomm", "Intel", "PayPal", "LinkedIn", "Deloitte", "KPMG", "EY", "PwC",
    "TechNova", "CloudScale",
)

_NUMBER_WORDS: Dict[str, float] = {
    "zero": 0.0, "one": 1.0, "two": 2.0, "three": 3.0, "four": 4.0,
    "five": 5.0, "six": 6.0, "seven": 7.0, "eight": 8.0, "nine": 9.0,
    "ten": 10.0, "eleven": 11.0, "twelve": 12.0, "thirteen": 13.0,
    "fourteen": 14.0, "fifteen": 15.0, "sixteen": 16.0, "seventeen": 17.0,
    "eighteen": 18.0, "nineteen": 19.0, "twenty": 20.0, "thirty": 30.0,
    "forty": 40.0, "fifty": 50.0, "sixty": 60.0, "seventy": 70.0,
    "eighty": 80.0, "ninety": 90.0, "hundred": 100.0,
}

_GENERIC_NON_EMPLOYERS = frozenset({
    "the", "a", "an", "your", "our", "this", "that", "hiring", "team",
    "hiring team", "placement", "placement cell", "experience", "education",
    "summary", "resume", "projects", "skills", "engineering", "software",
    "software engineer", "backend", "frontend", "fullstack", "full-stack",
    "developer", "intern", "internship", "company", "target company",
    "general", "university", "college", "school", "institute", "department",
    "dear", "sincerely", "best", "regards", "january", "february", "march",
    "april", "may", "june", "july", "august", "september", "october",
    "november", "december", "monday", "tuesday", "wednesday", "thursday",
    "friday", "saturday", "sunday", "remote", "hybrid", "india", "usa",
})

_GAP_ADVICE_PREFIX_RE = re.compile(
    r"(?:missing|lacks?|gap(?:s)?(?:\s+in)?|need(?:s)?(?:\s+to\s+learn)?|learn(?:ing)?|study(?:ing)?|add(?:ing)?|gain(?:ing)?|acquir(?:e|ing)|develop(?:ing)?|strengthen(?:ing)?|without|absent)\s+(?:skills?\s+(?:in|like|such\s+as)\s+)?$",
    re.IGNORECASE,
)

# Privacy-safe monitoring counters (counts only; no text stored)
_METRICS_LOCK = threading.Lock()
_MONITORING_METRICS: Dict[str, Any] = {
    "checks_run": 0,
    "outputs_flagged": 0,
    "ungrounded_skills_count": 0,
    "ungrounded_numbers_count": 0,
    "ungrounded_employers_count": 0,
    "by_output_type": {
        "summary": {"checks": 0, "flagged": 0, "ungrounded_items": 0},
        "bullet": {"checks": 0, "flagged": 0, "ungrounded_items": 0},
        "cover_letter": {"checks": 0, "flagged": 0, "ungrounded_items": 0},
        "general": {"checks": 0, "flagged": 0, "ungrounded_items": 0},
    },
}

_CACHED_COMPANIES: Optional[Set[str]] = None
_CACHED_SKILL_TERMS: Optional[List[str]] = None
_CACHED_CANONICAL_VARIANTS: Optional[Dict[str, Set[str]]] = None


def reset_grounding_monitoring_metrics() -> None:
    """Resets monitoring counters (primarily for unit testing)."""
    with _METRICS_LOCK:
        _MONITORING_METRICS["checks_run"] = 0
        _MONITORING_METRICS["outputs_flagged"] = 0
        _MONITORING_METRICS["ungrounded_skills_count"] = 0
        _MONITORING_METRICS["ungrounded_numbers_count"] = 0
        _MONITORING_METRICS["ungrounded_employers_count"] = 0
        for bucket in _MONITORING_METRICS["by_output_type"].values():
            bucket["checks"] = 0
            bucket["flagged"] = 0
            bucket["ungrounded_items"] = 0


def get_grounding_monitoring_metrics() -> Dict[str, Any]:
    """Returns a copy of privacy-safe aggregate grounding monitoring counts."""
    with _METRICS_LOCK:
        return {
            "checks_run": _MONITORING_METRICS["checks_run"],
            "outputs_flagged": _MONITORING_METRICS["outputs_flagged"],
            "ungrounded_skills_count": _MONITORING_METRICS["ungrounded_skills_count"],
            "ungrounded_numbers_count": _MONITORING_METRICS["ungrounded_numbers_count"],
            "ungrounded_employers_count": _MONITORING_METRICS["ungrounded_employers_count"],
            "by_output_type": {
                k: dict(v) for k, v in _MONITORING_METRICS["by_output_type"].items()
            },
        }


def _record_monitoring_counts(
    output_type: str,
    skills_cnt: int,
    numbers_cnt: int,
    employers_cnt: int,
) -> None:
    """Logs and updates aggregate counts only—never logs raw text or claims."""
    total = skills_cnt + numbers_cnt + employers_cnt
    bucket_key = output_type if output_type in _MONITORING_METRICS["by_output_type"] else "general"

    with _METRICS_LOCK:
        _MONITORING_METRICS["checks_run"] += 1
        bucket = _MONITORING_METRICS["by_output_type"][bucket_key]
        bucket["checks"] += 1
        if total > 0:
            _MONITORING_METRICS["outputs_flagged"] += 1
            _MONITORING_METRICS["ungrounded_skills_count"] += skills_cnt
            _MONITORING_METRICS["ungrounded_numbers_count"] += numbers_cnt
            _MONITORING_METRICS["ungrounded_employers_count"] += employers_cnt
            bucket["flagged"] += 1
            bucket["ungrounded_items"] += total

    if total > 0:
        logger.warning(
            "grounding_check_flagged output_type=%s total=%d skills=%d numbers=%d employers=%d",
            bucket_key,
            total,
            skills_cnt,
            numbers_cnt,
            employers_cnt,
        )
    else:
        logger.debug("grounding_check_clean output_type=%s", bucket_key)


def _get_skill_catalog_and_variants() -> Tuple[List[str], Dict[str, Set[str]]]:
    """Builds cached skill inventory and canonical -> variant lookup from skill_aliases.json."""
    global _CACHED_SKILL_TERMS, _CACHED_CANONICAL_VARIANTS
    if _CACHED_SKILL_TERMS is not None and _CACHED_CANONICAL_VARIANTS is not None:
        return _CACHED_SKILL_TERMS, _CACHED_CANONICAL_VARIANTS

    lookup, canonicals = _initialize_lookup_tables()
    variants_map: Dict[str, Set[str]] = {}
    all_terms: Set[str] = set(_BASE_KNOWN_SKILLS)

    for can in canonicals:
        key = can.lower()
        variants_map.setdefault(key, set()).add(can)
        all_terms.add(can)

    for alias_norm, can in lookup.items():
        key = can.lower()
        variants_map.setdefault(key, set()).add(alias_norm)
        variants_map[key].add(can)
        all_terms.add(alias_norm)

    for base in _BASE_KNOWN_SKILLS:
        can = get_canonical_skill(base)
        key = (can or base).lower()
        variants_map.setdefault(key, set()).add(base)

    # Sort longest first so multi-word/specific terms (e.g. "Spring Boot", "JavaScript")
    # match ahead of shorter prefixes ("Spring", "Java")
    sorted_terms = sorted(all_terms, key=lambda s: len(s), reverse=True)
    _CACHED_SKILL_TERMS = sorted_terms
    _CACHED_CANONICAL_VARIANTS = variants_map
    return _CACHED_SKILL_TERMS, _CACHED_CANONICAL_VARIANTS


def _build_boundary_regex(term: str) -> re.Pattern:
    """Builds a boundary-safe regex accounting for punctuation-heavy skills like C++, C#, .NET."""
    clean = term.strip()
    lower = clean.lower()
    if lower in ("c++", "c#", "c", "r", ".net"):
        return re.compile(
            r"(?<![A-Za-z0-9_])" + re.escape(clean) + r"(?![A-Za-z0-9_+.#])",
            re.IGNORECASE if lower != "c" and lower != "r" else 0,
        )
    return re.compile(
        r"(?<![A-Za-z0-9_])" + re.escape(clean) + r"(?![A-Za-z0-9_])",
        re.IGNORECASE,
    )


def _normalize_for_loose_skill_match(text: str) -> str:
    s = (text or "").lower()
    s = re.sub(r"[-_./]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def is_skill_grounded(skill: str, resume_text: str) -> bool:
    """
    Returns True if `skill` (or any canonical/alias variant in data/skill_aliases.json)
    is present in `resume_text`.
    """
    if not skill or not resume_text:
        return False

    clean = skill.strip()
    if _build_boundary_regex(clean).search(resume_text):
        return True

    canonical = get_canonical_skill(clean)
    _, variants_map = _get_skill_catalog_and_variants()
    candidates: Set[str] = {clean}
    if canonical:
        candidates.add(canonical)
        candidates.update(variants_map.get(canonical.lower(), set()))

    norm_resume = _normalize_for_loose_skill_match(resume_text)
    for variant in candidates:
        v = variant.strip()
        if not v:
            continue
        if _build_boundary_regex(v).search(resume_text):
            return True
        norm_v = _normalize_for_loose_skill_match(v)
        if len(norm_v) >= 3 and re.search(
            r"(?<![a-z0-9])" + re.escape(norm_v) + r"(?![a-z0-9])",
            norm_resume,
        ):
            return True

    return False


def extract_skill_claims(text: str, skip_gap_advice: bool = False) -> List[Tuple[str, int, int]]:
    """
    Extracts known skill mentions as `(matched_surface_text, start_idx, end_idx)` tuples.
    Avoids overlapping shorter substrings when a longer skill matched the same span.
    """
    if not text:
        return []

    catalog, _ = _get_skill_catalog_and_variants()
    claimed_spans: List[Tuple[int, int]] = []
    found: List[Tuple[str, int, int]] = []

    for term in catalog:
        # Skip single-letter ambiguous tokens unless uppercase C / R
        if len(term) <= 1 and term not in ("C", "R"):
            continue
        pattern = _build_boundary_regex(term)
        for m in pattern.finditer(text):
            s, e = m.start(), m.end()
            # Skip single-letter C/R if preceded/followed by dot/apostrophe (e.g. "C.V." or grade "C")
            if term in ("C", "R"):
                before = text[max(0, s - 8):s].lower()
                if any(marker in before for marker in ("grade ", "tier ", "section ", "option ")):
                    continue
            if any(not (e <= cs or s >= ce) for cs, ce in claimed_spans):
                continue
            if skip_gap_advice:
                prefix = text[max(0, s - 45):s]
                if _GAP_ADVICE_PREFIX_RE.search(prefix):
                    continue
            claimed_spans.append((s, e))
            found.append((m.group(0), s, e))

    found.sort(key=lambda item: item[1])
    return found


_BRACKETED_PLACEHOLDER_RE = re.compile(r"\[[^\]]+\]")
_NUMERIC_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_.])"
    r"[\$€£₹]?"
    r"\d{1,3}(?:,\d{3})*(?:\.\d+)?"
    r"(?:\s*(?:k|m|b|thousand|million|billion))?"
    r"(?:%|x|\+)?"
    r"(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
_LIST_ENUM_RE = re.compile(r"(?:^|\n)\s*\d+[\.\)]\s+")


def _parse_numeric_claim_value(raw_token: str) -> Optional[float]:
    """Converts formatted numbers ('10,000', '10k', '35%', '$50k', '1.5 million') to canonical float."""
    s = (raw_token or "").strip().lower()
    s = s.lstrip("$€£₹").rstrip("%+x").replace(",", "").strip()
    multiplier = 1.0
    for suffix, mult in (
        ("billion", 1_000_000_000.0),
        ("million", 1_000_000.0),
        ("thousand", 1_000.0),
        ("b", 1_000_000_000.0),
        ("m", 1_000_000.0),
        ("k", 1_000.0),
    ):
        if s.endswith(suffix):
            s = s[: -len(suffix)].strip()
            multiplier = mult
            break
    try:
        return float(s) * multiplier
    except ValueError:
        return None


def _is_calendar_year(raw_token: str, value: float) -> bool:
    clean = raw_token.strip().lstrip("$€£₹").rstrip("%+x")
    return clean.isdigit() and len(clean) == 4 and 1980 <= value <= 2039


def extract_resume_numeric_values(resume_text: str) -> Set[float]:
    """Extracts canonical numeric values (including English number words) from resume text."""
    values: Set[float] = set()
    if not resume_text:
        return values

    cleaned = _BRACKETED_PLACEHOLDER_RE.sub(" ", resume_text)
    for m in _NUMERIC_TOKEN_RE.finditer(cleaned):
        val = _parse_numeric_claim_value(m.group(0))
        if val is not None:
            values.add(val)

    for word, val in _NUMBER_WORDS.items():
        if re.search(rf"\b{word}\b", cleaned, re.IGNORECASE):
            values.add(val)

    return values


def extract_number_claims(text: str) -> List[Tuple[str, float, int, int]]:
    """
    Extracts quantitative numeric claims from AI output, ignoring bracketed
    placeholders (`[X%]`, `[number]+`), calendar years (1980-2039), and list ordinals.
    """
    if not text:
        return []

    ignored_spans: List[Tuple[int, int]] = [
        (m.start(), m.end()) for m in _BRACKETED_PLACEHOLDER_RE.finditer(text)
    ]
    ignored_spans.extend((m.start(), m.end()) for m in _LIST_ENUM_RE.finditer(text))

    # Ignore already-inserted "[not found in your resume]" annotations
    for m in re.finditer(r"\[[^\]]*not found in your resume[^\]]*\]", text, re.IGNORECASE):
        ignored_spans.append((m.start(), m.end()))

    claims: List[Tuple[str, float, int, int]] = []
    for m in _NUMERIC_TOKEN_RE.finditer(text):
        s, e = m.start(), m.end()
        if any(not (e <= is_ or s >= ie) for is_, ie in ignored_spans):
            continue
        raw = m.group(0).strip()
        val = _parse_numeric_claim_value(raw)
        if val is None:
            continue
        if _is_calendar_year(raw, val):
            continue
        claims.append((raw, val, s, e))

    # Also inspect explicit spelled-out quantity phrases like "team of ten"
    word_pattern = re.compile(
        r"\b(?:team of|managed|led|over|more than)\s+(" + "|".join(_NUMBER_WORDS.keys()) + r")\b",
        re.IGNORECASE,
    )
    for m in word_pattern.finditer(text):
        word = m.group(1).lower()
        val = _NUMBER_WORDS[word]
        s, e = m.start(1), m.end(1)
        if any(not (e <= is_ or s >= ie) for is_, ie in ignored_spans):
            continue
        claims.append((m.group(1), val, s, e))

    return claims


def is_number_grounded(value: float, resume_values: Set[float]) -> bool:
    """Returns True if `value` matches any canonical numeric value from the resume."""
    return any(math.isclose(value, rv, rel_tol=1e-6, abs_tol=1e-6) for rv in resume_values)


def _get_known_employers() -> Set[str]:
    global _CACHED_COMPANIES
    if _CACHED_COMPANIES is not None:
        return _CACHED_COMPANIES

    employers: Set[str] = set(_KNOWN_EMPLOYERS_SEED)
    try:
        if os.path.exists(_COMPANIES_PATH):
            with open(_COMPANIES_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                for name in data.keys():
                    clean = str(name).strip()
                    if clean and clean.lower() != "general":
                        employers.add(clean)
    except Exception:
        pass
    _CACHED_COMPANIES = employers
    return _CACHED_COMPANIES


def _normalize_company_name(name: str) -> str:
    s = (name or "").lower().strip()
    s = re.sub(r"[.,'\"]+", " ", s)
    s = re.sub(
        r"\b(?:inc|corp|corporation|llc|ltd|limited|pvt|private|co|company)\b",
        "",
        s,
    )
    return re.sub(r"\s+", " ", s).strip()


_PREPOSITION_EMPLOYER_RE = re.compile(
    r"\b(?:interned\s+at|worked\s+at|employed\s+at|experience\s+at|role\s+at|position\s+at|joined|at|with)\s+"
    r"([A-Z][A-Za-z0-9&.\-]*(?:\s+[A-Z][A-Za-z0-9&.\-]*){0,3})"
)
_SUFFIX_EMPLOYER_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&.\-]*(?:\s+[A-Z][A-Za-z0-9&.\-]*){0,3}\s+"
    r"(?:Inc\.?|Corp\.?|Corporation|LLC|Ltd\.?|Limited|Pvt\.?\s*Ltd\.?|Technologies|Systems|Labs|Solutions))\b"
)


def extract_employer_claims(text: str) -> List[Tuple[str, int, int]]:
    """Extracts named employer/company claims from AI output text."""
    if not text:
        return []

    skills_lower = {normalize_skill_token(t) for t in _get_skill_catalog_and_variants()[0]}
    claimed_spans: List[Tuple[int, int]] = []
    found: List[Tuple[str, int, int]] = []

    def _add_match(name: str, s: int, e: int) -> None:
        clean = name.strip().rstrip(".,;:!?")
        if not clean or len(clean) < 2:
            return
        lower = clean.lower()
        if lower in _GENERIC_NON_EMPLOYERS or normalize_skill_token(clean) in skills_lower:
            return
        # Reject multi-word phrases composed purely of generic roles/words
        words = lower.split()
        if all(w in _GENERIC_NON_EMPLOYERS or w in skills_lower for w in words):
            return
        if any(not (e <= cs or s >= ce) for cs, ce in claimed_spans):
            return
        claimed_spans.append((s, e))
        found.append((clean, s, s + len(clean)))

    # 1. Explicit known employer names (longest first)
    known = sorted(_get_known_employers(), key=len, reverse=True)
    for comp in known:
        pattern = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(comp) + r"(?![A-Za-z0-9_])", re.IGNORECASE)
        for m in pattern.finditer(text):
            _add_match(m.group(0), m.start(), m.end())

    # 2. Corporate-suffixed company names ("Bluepine Systems", "Apex Corp")
    for m in _SUFFIX_EMPLOYER_RE.finditer(text):
        _add_match(m.group(1), m.start(1), m.end(1))

    # 3. Preposition-introduced capitalized entities ("worked at Vertex Analytics")
    for m in _PREPOSITION_EMPLOYER_RE.finditer(text):
        cand = m.group(1).strip()
        # Skip single lowercase-ish or common tech/generic words
        if cand.lower() in _GENERIC_NON_EMPLOYERS or cand.lower() in skills_lower:
            continue
        # Require either multiple capitalized words or an explicit contextual verb like "worked at"
        lead = text[max(0, m.start()):m.start(1)].lower()
        if len(cand.split()) >= 2 or any(k in lead for k in ("worked at", "interned at", "employed at", "experience at", "joined")):
            _add_match(cand, m.start(1), m.end(1))

    found.sort(key=lambda item: item[1])
    return found


def is_employer_grounded(
    employer: str,
    resume_text: str,
    job_description: str = "",
    target_company: str = "",
    allow_jd_employers: bool = True,
) -> bool:
    """
    Checks if `employer` matches the resume text (and target JD/company when `allow_jd_employers=True`).
    Handles corporate suffix variations (e.g. 'Acme' vs 'Acme Corp.').
    """
    norm_emp = _normalize_company_name(employer)
    if not norm_emp:
        return True

    sources = [resume_text or ""]
    if allow_jd_employers:
        sources.append(job_description or "")
        sources.append(target_company or "")

    for src in sources:
        if not src:
            continue
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(employer.strip()) + r"(?![A-Za-z0-9_])", src, re.IGNORECASE):
            return True
        norm_src = _normalize_company_name(src)
        if len(norm_emp) >= 3 and re.search(
            r"(?<![a-z0-9])" + re.escape(norm_emp) + r"(?![a-z0-9])",
            norm_src,
        ):
            return True
    return False


def _annotate_spans(text: str, ungrounded_items: List[Dict[str, Any]]) -> str:
    """
    Inserts visible `[not found in your resume]` markers next to ungrounded claims
    without deleting any part of the original AI output.
    """
    if not text or not ungrounded_items:
        return text

    # Sort descending by end position so earlier spans keep valid offsets
    spans = sorted(
        [item for item in ungrounded_items if item.get("end") is not None],
        key=lambda item: item["end"],
        reverse=True,
    )
    annotated = text
    last_inserted_pos = len(annotated) + 1
    for item in spans:
        pos = item["end"]
        if pos >= last_inserted_pos:
            continue
        # Avoid double-tagging if already annotated right after span
        tail = annotated[pos:pos + 35].lower()
        if NOT_FOUND_NOTE in tail:
            continue
        marker = f" [{NOT_FOUND_NOTE}]"
        annotated = annotated[:pos] + marker + annotated[pos:]
        last_inserted_pos = pos
    return annotated


def check_text_grounding(
    ai_text: str,
    resume_text: str,
    job_description: str = "",
    target_company: str = "",
    output_type: str = "general",
    allow_jd_employers: bool = True,
    skip_gap_advice_skills: bool = False,
) -> Dict[str, Any]:
    """
    Runs deterministic post-processing grounding check over AI-generated text.
    Compares skills, numbers, and employer claims against `resume_text` (and JD/company
    for target employers when permitted). Marks ungrounded claims visibly with
    `[not found in your resume]` and logs counts without storing text.
    """
    text = ai_text or ""
    if not text.strip():
        _record_monitoring_counts(output_type, 0, 0, 0)
        return {
            "is_grounded": True,
            "text": text,
            "original_text": text,
            "ungrounded_items": [],
            "ungrounded_skills": [],
            "ungrounded_numbers": [],
            "ungrounded_employers": [],
            "counts": {"skills": 0, "numbers": 0, "employers": 0, "total_ungrounded": 0},
            "warning_note": "",
        }

    ungrounded_items: List[Dict[str, Any]] = []
    ungrounded_skills: List[str] = []
    ungrounded_numbers: List[str] = []
    ungrounded_employers: List[str] = []
    used_spans: List[Tuple[int, int]] = []

    def _span_overlaps(s: int, e: int) -> bool:
        return any(not (e <= us or s >= ue) for us, ue in used_spans)

    # 1. Check employers first so company names containing tech tokens aren't double-flagged
    for emp_text, s, e in extract_employer_claims(text):
        if not is_employer_grounded(
            emp_text,
            resume_text=resume_text,
            job_description=job_description,
            target_company=target_company,
            allow_jd_employers=allow_jd_employers,
        ):
            used_spans.append((s, e))
            ungrounded_employers.append(emp_text)
            ungrounded_items.append({
                "category": "employer",
                "claim": emp_text,
                "start": s,
                "end": e,
                "note": f"Employer '{emp_text}' ({NOT_FOUND_NOTE})",
            })

    # 2. Check skills using normalized matching & data/skill_aliases.json
    for skill_text, s, e in extract_skill_claims(text, skip_gap_advice=skip_gap_advice_skills):
        if _span_overlaps(s, e):
            continue
        if not is_skill_grounded(skill_text, resume_text):
            used_spans.append((s, e))
            ungrounded_skills.append(skill_text)
            ungrounded_items.append({
                "category": "skill",
                "claim": skill_text,
                "start": s,
                "end": e,
                "note": f"Skill '{skill_text}' ({NOT_FOUND_NOTE})",
            })

    # 3. Check numbers / quantitative achievement claims
    resume_numbers = extract_resume_numeric_values(resume_text)
    for num_raw, num_val, s, e in extract_number_claims(text):
        if _span_overlaps(s, e):
            continue
        if not is_number_grounded(num_val, resume_numbers):
            used_spans.append((s, e))
            ungrounded_numbers.append(num_raw)
            ungrounded_items.append({
                "category": "number",
                "claim": num_raw,
                "start": s,
                "end": e,
                "note": f"Metric '{num_raw}' ({NOT_FOUND_NOTE})",
            })

    skills_cnt = len(ungrounded_skills)
    numbers_cnt = len(ungrounded_numbers)
    employers_cnt = len(ungrounded_employers)
    total_cnt = skills_cnt + numbers_cnt + employers_cnt

    _record_monitoring_counts(output_type, skills_cnt, numbers_cnt, employers_cnt)

    annotated_text = _annotate_spans(text, ungrounded_items) if ungrounded_items else text
    warning_note = ""
    if ungrounded_items:
        labels = [item["claim"] for item in ungrounded_items]
        warning_note = f"Ungrounded claim(s) {NOT_FOUND_NOTE}: {', '.join(labels)}"

    return {
        "is_grounded": total_cnt == 0,
        "text": annotated_text,
        "original_text": text,
        "ungrounded_items": ungrounded_items,
        "ungrounded_skills": ungrounded_skills,
        "ungrounded_numbers": ungrounded_numbers,
        "ungrounded_employers": ungrounded_employers,
        "counts": {
            "skills": skills_cnt,
            "numbers": numbers_cnt,
            "employers": employers_cnt,
            "total_ungrounded": total_cnt,
        },
        "warning_note": warning_note,
    }


def check_summary_grounding(
    summary_text: str,
    resume_text: str,
    job_description: str = "",
    target_company: str = "",
) -> Dict[str, Any]:
    """Post-processing grounding check specialized for AI-generated summaries."""
    return check_text_grounding(
        ai_text=summary_text,
        resume_text=resume_text,
        job_description=job_description,
        target_company=target_company,
        output_type="summary",
        allow_jd_employers=True,
        skip_gap_advice_skills=True,
    )


def check_bullet_grounding(
    bullet_text: str,
    resume_text: str,
) -> Dict[str, Any]:
    """Post-processing grounding check specialized for AI-generated resume bullets."""
    return check_text_grounding(
        ai_text=bullet_text,
        resume_text=resume_text,
        job_description="",
        target_company="",
        output_type="bullet",
        allow_jd_employers=False,
        skip_gap_advice_skills=False,
    )


def check_cover_letter_grounding(
    cover_letter_text: str,
    resume_text: str,
    job_description: str = "",
    target_company: str = "",
) -> Dict[str, Any]:
    """Post-processing grounding check specialized for AI-generated cover letters."""
    return check_text_grounding(
        ai_text=cover_letter_text,
        resume_text=resume_text,
        job_description=job_description,
        target_company=target_company,
        output_type="cover_letter",
        allow_jd_employers=True,
        skip_gap_advice_skills=False,
    )
