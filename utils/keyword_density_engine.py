import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
        "have", "in", "into", "is", "it", "its", "of", "on", "or", "that", "the",
        "their", "this", "to", "using", "via", "was", "were", "with", "within",
        "across", "over", "under", "per", "all", "new", "end", "based", "b", "e",
    }
)

EXPECTED_RESUME_SECTIONS: List[Dict[str, Any]] = [
    {
        "id": "education",
        "label": "Education",
        "patterns": (r"^education\b", r"^academic\b", r"^qualification\b"),
    },
    {
        "id": "skills",
        "label": "Technical Skills",
        "patterns": (r"^technical\s+skills\b", r"^skills\b", r"^core\s+competencies\b", r"^technologies\b"),
    },
    {
        "id": "experience",
        "label": "Experience / Internships",
        "patterns": (r"^experience\b", r"^work\s+experience\b", r"^internships?\b", r"^employment\b"),
    },
    {
        "id": "projects",
        "label": "Projects",
        "patterns": (r"^projects?\b", r"^personal\s+projects?\b", r"^academic\s+projects?\b"),
    },
    {
        "id": "achievements",
        "label": "Achievements / Leadership",
        "patterns": (r"^achievements?\b", r"^honors?\b", r"^awards?\b", r"^leadership\b", r"^certifications?\b"),
    },
]

TECHNICAL_SKILL_CANONICAL: Dict[str, str] = {
    "python": "Python",
    "java": "Java",
    "c++": "C++",
    "cpp": "C++",
    "c": "C",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "react": "React",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "angular": "Angular",
    "flask": "Flask",
    "fastapi": "FastAPI",
    "django": "Django",
    "spring": "Spring Boot",
    "sql": "SQL",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "sqlite": "SQLite",
    "mongodb": "MongoDB",
    "redis": "Redis",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "git": "Git",
    "github": "GitHub",
    "linux": "Linux",
    "rest": "REST API",
    "graphql": "GraphQL",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "scikit-learn": "scikit-learn",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "html": "HTML",
    "css": "CSS",
    "tailwind": "Tailwind CSS",
}


class KeywordDensityError(Exception):
    """Raised when resume text input fails validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _detect_sections_and_line_map(lines: List[str]) -> Tuple[List[Dict[str, Any]], List[str]]:
    detected: List[Dict[str, Any]] = []
    detected_ids: set[str] = set()
    line_sections: List[str] = []
    current_section = "Header / Summary"
    total_lines = max(1, len(lines))

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip().rstrip(":").strip()
        lowered = stripped.lower()
        matched_sec = None

        if len(stripped) <= 45 and not stripped.startswith(("-", "•", "*")):
            for sec in EXPECTED_RESUME_SECTIONS:
                if any(re.match(pat, lowered) for pat in sec["patterns"]):
                    matched_sec = sec
                    break

        if matched_sec:
            current_section = matched_sec["label"]
            if matched_sec["id"] not in detected_ids:
                detected_ids.add(matched_sec["id"])
                detected.append(
                    {
                        "id": matched_sec["id"],
                        "label": matched_sec["label"],
                        "line_number": idx + 1,
                        "position_pct": round(((idx + 1) / total_lines) * 100.0, 1),
                    }
                )

        line_sections.append(current_section)

    missing = [
        {"id": sec["id"], "label": sec["label"]}
        for sec in EXPECTED_RESUME_SECTIONS
        if sec["id"] not in detected_ids
    ]
    return detected, missing, line_sections


def _tokenize_resume_words(text: str) -> List[str]:
    return re.findall(r"[A-Za-z][A-Za-z0-9.+#-]*", text or "")


def analyze_resume_keyword_density(
    resume_text: str,
    repeat_threshold_count: int = 4,
    repeat_threshold_pct: float = 2.4,
) -> Dict[str, Any]:
    """
    Audits resume text for:
      1. Missing standard resume section headers (`Education`, `Technical Skills`,
         `Experience / Internships`, `Projects`, `Achievements / Leadership`)
      2. Over-repeated words / buzzwords (count >= `repeat_threshold_count` and
         density >= `repeat_threshold_pct`)
      3. Top technical skills with frequency, density %, section distribution, and
         warnings when a core skill appears only in the bottom third of the resume
    """
    raw = (resume_text or "").strip()
    if len(raw) < 40:
        raise KeywordDensityError(
            "Please paste at least 40 characters of resume text to run a lexical and section audit."
        )
    if len(raw) > 25000:
        raise KeywordDensityError("Resume text exceeds maximum allowed length of 25,000 characters.")

    lines = raw.splitlines()
    total_lines = max(1, len(lines))
    detected_sections, missing_sections, line_sections = _detect_sections_and_line_map(lines)

    all_tokens = _tokenize_resume_words(raw)
    total_words = len(all_tokens)
    if total_words < 10:
        raise KeywordDensityError("Resume text must contain at least 10 words.")

    content_words = [
        tok.lower()
        for tok in all_tokens
        if len(tok) >= 2 and tok.lower() not in STOPWORDS
    ]
    unique_content_words = len(set(content_words))
    lexical_diversity_pct = round(
        (unique_content_words / max(1, len(content_words))) * 100.0, 1
    )

    # Track per-word counts and line occurrences
    word_counts: Counter[str] = Counter()
    word_lines: Dict[str, List[int]] = {}
    word_sections: Dict[str, set[str]] = {}

    for line_idx, line in enumerate(lines):
        sec_label = line_sections[line_idx]
        for tok in _tokenize_resume_words(line):
            norm = tok.lower()
            if len(norm) < 2 or norm in STOPWORDS:
                continue
            word_counts[norm] += 1
            word_lines.setdefault(norm, []).append(line_idx + 1)
            word_sections.setdefault(norm, set()).add(sec_label)

    # Over-repeated terms (excluding canonical tech skills unless excessively stuffed >= 7 times)
    over_repeated_words: List[Dict[str, Any]] = []
    for word, count in word_counts.most_common(40):
        density_pct = round((count / total_words) * 100.0, 2)
        is_tech = word in TECHNICAL_SKILL_CANONICAL
        if is_tech and count < 7:
            continue
        if count >= repeat_threshold_count and density_pct >= repeat_threshold_pct:
            over_repeated_words.append(
                {
                    "word": word,
                    "count": count,
                    "density_pct": density_pct,
                    "sections": sorted(word_sections.get(word, set())),
                    "recommendation": (
                        f"'{word}' appears {count} times ({density_pct}% density) — vary phrasing with synonyms or action verbs."
                    ),
                }
            )

    # Top technical skills & section-placement analysis
    tech_skills_report: List[Dict[str, Any]] = []
    buried_skills_count = 0

    for word, count in word_counts.most_common():
        if word not in TECHNICAL_SKILL_CANONICAL:
            continue
        canonical = TECHNICAL_SKILL_CANONICAL[word]
        lines_seen = word_lines.get(word, [1])
        first_line = min(lines_seen)
        first_pos_pct = round((first_line / total_lines) * 100.0, 1)
        is_buried = first_pos_pct > 68.0
        if is_buried:
            buried_skills_count += 1

        tech_skills_report.append(
            {
                "skill": canonical,
                "count": count,
                "density_pct": round((count / total_words) * 100.0, 2),
                "first_appearance_pct": first_pos_pct,
                "sections": sorted(word_sections.get(word, set())),
                "placement_status": (
                    "Buried in Bottom Third — surface in Top Skills/Summary"
                    if is_buried
                    else "Well-Placed (Top / Middle)"
                ),
                "is_buried": is_buried,
            }
        )

    # Compute overall balance & readability score (0-100)
    score = 100
    score -= len(missing_sections) * 10
    score -= len(over_repeated_words) * 8
    score -= buried_skills_count * 5
    if not tech_skills_report:
        score -= 15
    if lexical_diversity_pct < 45.0:
        score -= 10
    balance_score = max(0, min(100, score))

    audit = {
        "summary": {
            "balance_score": balance_score,
            "total_words": total_words,
            "unique_content_words": unique_content_words,
            "lexical_diversity_pct": lexical_diversity_pct,
            "over_repeated_count": len(over_repeated_words),
            "missing_sections_count": len(missing_sections),
            "detected_skills_count": len(tech_skills_report),
            "buried_skills_count": buried_skills_count,
        },
        "detected_sections": detected_sections,
        "missing_sections": missing_sections,
        "over_repeated_words": over_repeated_words[:12],
        "top_technical_skills": tech_skills_report[:15],
    }
    audit["markdown_report"] = render_keyword_density_markdown(audit)
    return audit


def render_keyword_density_markdown(audit: Dict[str, Any]) -> str:
    s = audit["summary"]
    lines: List[str] = [
        "# Technical Resume Keyword Density & Section-Placement Audit",
        "",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Keyword Balance & Structure Score:** **{s['balance_score']} / 100**",
        f"- **Total Words:** {s['total_words']} ({s['unique_content_words']} unique content words | {s['lexical_diversity_pct']}% lexical diversity)",
        "",
        "## Section Header Placement",
        "",
    ]

    if audit["detected_sections"]:
        for sec in audit["detected_sections"]:
            lines.append(f"- [x] **{sec['label']}** (Line {sec['line_number']} — {sec['position_pct']}% down page)")
    if audit["missing_sections"]:
        for sec in audit["missing_sections"]:
            lines.append(f"- [ ] **Missing Section:** `{sec['label']}`")

    lines.extend(["", "## Top Technical Skills & Placement", ""])
    if audit["top_technical_skills"]:
        lines.extend(
            [
                "| Skill | Mentions | Density (%) | First Seen (%) | Placement Status |",
                "| :--- | ---: | ---: | ---: | :--- |",
            ]
        )
        for sk in audit["top_technical_skills"]:
            lines.append(
                f"| {sk['skill']} | {sk['count']} | {sk['density_pct']}% | {sk['first_appearance_pct']}% | {sk['placement_status']} |"
            )
    else:
        lines.append("_No canonical technical skills detected._")

    lines.extend(["", "## Over-Repeated Words & Buzzword Alerts", ""])
    if audit["over_repeated_words"]:
        for item in audit["over_repeated_words"]:
            lines.append(
                f"- **`{item['word']}`** ({item['count']}x, {item['density_pct']}%) — {item['recommendation']}"
            )
    else:
        lines.append("_No over-repeated words or buzzword stuffing detected._")

    lines.append("")
    return "\n".join(lines)
