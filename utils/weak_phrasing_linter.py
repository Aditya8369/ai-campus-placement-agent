"""
Local Rule-Based Weak Phrasing Linter
=====================================
Detects weak resume phrasing locally without any AI calls so results are
instant and repeatable:
1. passive_voice: Passive constructions (e.g., "was developed by", "were built")
2. filler_phrase: Filler/weak openings (e.g., "responsible for", "worked on")
3. first_person_pronoun: First-person pronouns ("I", "my", "we", "our", "me")
4. inconsistent_tense: Mixed present vs. past tense opening verbs across bullets
5. repeated_opening_verb: Same opening verb repeated across multiple bullets

Each finding includes the original sentence and a concrete suggested replacement.
"""

import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

RULES_CATALOG: List[Dict[str, str]] = [
    {
        "rule_id": "passive_voice",
        "name": "Passive Voice",
        "description": "Flags passive constructions such as 'was developed by' or 'were implemented' and suggests active phrasing.",
    },
    {
        "rule_id": "filler_phrase",
        "name": "Filler Phrase",
        "description": "Flags weak filler phrases such as 'responsible for', 'worked on', 'helped with', 'duties included', and 'in order to'.",
    },
    {
        "rule_id": "first_person_pronoun",
        "name": "First-Person Pronoun",
        "description": "Flags first-person pronouns (I, me, my, mine, we, our, ours, us) that do not belong in resume bullet points.",
    },
    {
        "rule_id": "inconsistent_tense",
        "name": "Inconsistent Tense",
        "description": "Flags bullet points whose opening verb tense conflicts with the dominant tense used across the resume.",
    },
    {
        "rule_id": "repeated_opening_verb",
        "name": "Repeated Opening Verb",
        "description": "Flags opening action verbs repeated 3 or more times and suggests stronger, varied alternatives.",
    },
]

# Passive voice patterns: auxiliary + past participle
PASSIVE_VOICE_PATTERN = re.compile(
    r"\b(?:was|were|is|are|been|being)\s+"
    r"(?!(?:able|available|active|aware|present|ready|responsible|involved|part)\b)"
    r"([a-z]+(?:ed|en|t))\b(?:\s+by\b)?",
    re.IGNORECASE,
)

# Common irregular past participles for passive detection
IRREGULAR_PASSIVE_PARTICIPLES = {
    "built", "made", "written", "done", "seen", "found", "given", "taken",
    "shown", "known", "held", "kept", "led", "left", "put", "run", "set",
    "sent", "spent", "taught", "told", "understood", "won", "chosen", "driven",
}

FILLER_PHRASES: List[Tuple[re.Pattern, str, str]] = [
    (
        re.compile(r"\b(?:was\s+)?responsible\s+for\s+([a-z]+ing)\b", re.IGNORECASE),
        "Replace 'responsible for <verb>ing' with a direct past-tense action verb.",
        "",
    ),
    (
        re.compile(r"\b(?:was\s+)?responsible\s+for\b", re.IGNORECASE),
        "Replace 'responsible for' with a direct action verb like 'Led', 'Managed', or 'Built'.",
        "Led",
    ),
    (
        re.compile(r"\bduties\s+included\b", re.IGNORECASE),
        "Remove 'duties included' and start directly with an action verb.",
        "",
    ),
    (
        re.compile(r"\bworked\s+(?:on|with|in)\b", re.IGNORECASE),
        "Replace 'worked on/with' with a specific verb such as 'Engineered', 'Built', or 'Collaborated on'.",
        "Built",
    ),
    (
        re.compile(r"\b(?:helped|assisted)\s+(?:with|in|to)\b", re.IGNORECASE),
        "Replace 'helped/assisted with' with 'Contributed to' or 'Supported'.",
        "Supported",
    ),
    (
        re.compile(r"\btasked\s+with\b", re.IGNORECASE),
        "Remove 'tasked with' and state what you accomplished directly.",
        "Executed",
    ),
    (
        re.compile(r"\binvolved\s+in\b", re.IGNORECASE),
        "Replace 'involved in' with your specific role, e.g., 'Contributed to' or 'Delivered'.",
        "Contributed to",
    ),
    (
        re.compile(r"\bin\s+order\s+to\b", re.IGNORECASE),
        "Replace wordy 'in order to' with 'to'.",
        "to",
    ),
]

FIRST_PERSON_PATTERN = re.compile(r"\b(I|me|my|mine|we|our|ours|us)\b")

# Common present-tense 3rd-person singular or base opening verbs vs past tense
PRESENT_OPENING_VERBS: Dict[str, str] = {
    "build": "Built", "builds": "Built",
    "create": "Created", "creates": "Created",
    "develop": "Developed", "develops": "Developed",
    "design": "Designed", "designs": "Designed",
    "implement": "Implemented", "implements": "Implemented",
    "manage": "Managed", "manages": "Managed",
    "lead": "Led", "leads": "Led",
    "write": "Wrote", "writes": "Wrote",
    "maintain": "Maintained", "maintains": "Maintained",
    "test": "Tested", "tests": "Tested",
    "deploy": "Deployed", "deploys": "Deployed",
    "optimize": "Optimized", "optimizes": "Optimized",
    "automate": "Automated", "automates": "Automated",
    "analyze": "Analyzed", "analyzes": "Analyzed",
    "improve": "Improved", "improves": "Improved",
    "reduce": "Reduced", "reduces": "Reduced",
    "increase": "Increased", "increases": "Increased",
    "deliver": "Delivered", "delivers": "Delivered",
}

PAST_IRREGULAR_OPENING_VERBS = {
    "built", "led", "wrote", "made", "ran", "sent", "kept", "held",
    "drove", "found", "gave", "took", "won", "set", "put",
}

VERB_SYNONYMS: Dict[str, List[str]] = {
    "built": ["Engineered", "Architected", "Constructed", "Developed"],
    "developed": ["Engineered", "Implemented", "Built", "Delivered"],
    "created": ["Designed", "Authored", "Launched", "Established"],
    "worked": ["Engineered", "Delivered", "Executed", "Implemented"],
    "managed": ["Directed", "Coordinated", "Led", "Oversaw"],
    "implemented": ["Engineered", "Integrated", "Deployed", "Built"],
    "designed": ["Architected", "Crafted", "Structured", "Modeled"],
    "led": ["Spearheaded", "Directed", "Guided", "Orchestrated"],
}

DEFAULT_SYNONYMS = ["Engineered", "Implemented", "Architected", "Delivered", "Optimized"]

SECTION_HEADING_RE = re.compile(
    r"^(?:education|experience|work\s+experience|projects|skills|technical\s+skills|"
    r"certifications|summary|objective|achievements|awards|publications)\s*:?$",
    re.IGNORECASE,
)


def _strip_bullet_prefix(line: str) -> str:
    return re.sub(r"^\s*(?:[-*•●▪◦]|\d+[.)])\s*", "", line).strip()


def _is_bullet_or_sentence_line(raw_line: str) -> bool:
    stripped = raw_line.strip()
    if not stripped or len(stripped.split()) < 3:
        return False
    if SECTION_HEADING_RE.match(stripped):
        return False
    if "@" in stripped or stripped.lower().startswith(("http://", "https://", "email:", "phone:")):
        return False
    return True


def _gerund_to_past(gerund: str) -> str:
    w = gerund.lower()
    mapping = {
        "building": "Built",
        "writing": "Wrote",
        "leading": "Led",
        "making": "Made",
        "running": "Ran",
        "developing": "Developed",
        "managing": "Managed",
        "designing": "Designed",
        "implementing": "Implemented",
        "creating": "Created",
        "testing": "Tested",
        "maintaining": "Maintained",
        "deploying": "Deployed",
        "optimizing": "Optimized",
        "automating": "Automated",
        "analyzing": "Analyzed",
    }
    if w in mapping:
        return mapping[w]
    if w.endswith("ing") and len(w) > 4:
        stem = w[:-3]
        if stem.endswith(("e",)):
            return (stem + "d").capitalize()
        return (stem + "ed").capitalize()
    return gerund.capitalize()


def lint_resume_phrasing(
    text: str,
    repeat_threshold: int = 3,
) -> Dict[str, Any]:
    """
    Runs all local phrasing rules on resume text without any AI call.
    Returns findings with original sentence and suggested replacement.
    """
    if not text or not isinstance(text, str) or not text.strip():
        return {
            "success": True,
            "is_clean": True,
            "total_findings": 0,
            "counts_by_rule": {r["rule_id"]: 0 for r in RULES_CATALOG},
            "findings": [],
            "rules_catalog": RULES_CATALOG,
        }

    findings: List[Dict[str, Any]] = []
    lines = text.splitlines()

    opening_verbs_info: List[Tuple[int, str, str, str]] = []  # (line_no, clean_line, verb_lower, tense)

    for line_no, raw_line in enumerate(lines, start=1):
        if not _is_bullet_or_sentence_line(raw_line):
            continue

        sentence = _strip_bullet_prefix(raw_line)
        if not sentence:
            continue

        # 1. Filler phrases (check before passive so "was responsible for" gives filler suggestion)
        matched_responsible = False
        for pattern, explanation, replacement in FILLER_PHRASES:
            m = pattern.search(sentence)
            if m:
                matched_text = m.group(0)
                if "responsible" in matched_text.lower():
                    matched_responsible = True
                if m.lastindex and m.lastindex >= 1:
                    past_verb = _gerund_to_past(m.group(1))
                    suggested = pattern.sub(past_verb, sentence, count=1).strip()
                elif replacement:
                    suggested = pattern.sub(replacement, sentence, count=1).strip()
                else:
                    suggested = pattern.sub("", sentence, count=1).strip()
                    if suggested:
                        suggested = suggested[0].upper() + suggested[1:]
                suggested = re.sub(r"\s{2,}", " ", suggested).strip()
                findings.append({
                    "rule_id": "filler_phrase",
                    "rule_name": "Filler Phrase",
                    "line_number": line_no,
                    "original_sentence": sentence,
                    "matched_text": matched_text,
                    "explanation": explanation,
                    "suggested_replacement": suggested,
                })
                break

        # 2. Passive voice
        if not matched_responsible:
            pm = PASSIVE_VOICE_PATTERN.search(sentence)
            if pm:
                participle = pm.group(1).lower()
                if participle.endswith("ed") or participle in IRREGULAR_PASSIVE_PARTICIPLES:
                    active_verb = participle.capitalize()
                    # Build clean active suggestion
                    suggested = PASSIVE_VOICE_PATTERN.sub(active_verb, sentence, count=1)
                    suggested = re.sub(r"\b(?:the|a|an)\s+([a-z]+)\s+" + re.escape(active_verb), rf"{active_verb} the \1", suggested, flags=re.IGNORECASE)
                    suggested = re.sub(r"\s{2,}", " ", suggested).strip()
                    findings.append({
                        "rule_id": "passive_voice",
                        "rule_name": "Passive Voice",
                        "line_number": line_no,
                        "original_sentence": sentence,
                        "matched_text": pm.group(0),
                        "explanation": "Passive voice weakens ownership. Rewrite in active voice starting with a strong action verb.",
                        "suggested_replacement": suggested,
                    })

        # 3. First-person pronouns
        fpm = FIRST_PERSON_PATTERN.search(sentence)
        if fpm:
            suggested = re.sub(r"^(?:I|We)\s+", "", sentence).strip()
            suggested = re.sub(r"\b(?:my|our)\s+", "the ", suggested, flags=re.IGNORECASE)
            suggested = re.sub(r"\b(?:me|us)\b", "the team", suggested, flags=re.IGNORECASE)
            suggested = re.sub(r"\s{2,}", " ", suggested).strip()
            if suggested:
                suggested = suggested[0].upper() + suggested[1:]
            findings.append({
                "rule_id": "first_person_pronoun",
                "rule_name": "First-Person Pronoun",
                "line_number": line_no,
                "original_sentence": sentence,
                "matched_text": fpm.group(0),
                "explanation": "Avoid first-person pronouns (I, my, we, our) in resume bullets.",
                "suggested_replacement": suggested,
            })

        # Track opening verb for tense consistency & repetition checks
        first_word_match = re.match(r"^([A-Za-z-]+)\b", sentence)
        if first_word_match:
            w = first_word_match.group(1)
            w_lower = w.lower()
            if w_lower in PRESENT_OPENING_VERBS:
                opening_verbs_info.append((line_no, sentence, w_lower, "present"))
            elif w_lower.endswith("ed") or w_lower in PAST_IRREGULAR_OPENING_VERBS:
                opening_verbs_info.append((line_no, sentence, w_lower, "past"))

    # 4. Inconsistent tense across bullets
    tense_counts = Counter(tense for _, _, _, tense in opening_verbs_info)
    if tense_counts["past"] > 0 and tense_counts["present"] > 0:
        dominant = "past" if tense_counts["past"] >= tense_counts["present"] else "present"
        minority = "present" if dominant == "past" else "past"
        for line_no, sentence, verb_lower, tense in opening_verbs_info:
            if tense == minority:
                if dominant == "past" and verb_lower in PRESENT_OPENING_VERBS:
                    replacement_verb = PRESENT_OPENING_VERBS[verb_lower]
                    suggested = re.sub(r"^[A-Za-z-]+\b", replacement_verb, sentence, count=1)
                else:
                    suggested = sentence
                findings.append({
                    "rule_id": "inconsistent_tense",
                    "rule_name": "Inconsistent Tense",
                    "line_number": line_no,
                    "original_sentence": sentence,
                    "matched_text": sentence.split()[0],
                    "explanation": f"Uses {tense} tense while most bullets use {dominant} tense. Keep verb tense consistent.",
                    "suggested_replacement": suggested,
                })

    # 5. Repeated opening verbs
    verb_counts = Counter(verb_lower for _, _, verb_lower, _ in opening_verbs_info)
    seen_repeated_verbs = set()
    for line_no, sentence, verb_lower, _ in opening_verbs_info:
        if verb_counts[verb_lower] >= repeat_threshold:
            if verb_lower not in seen_repeated_verbs:
                seen_repeated_verbs.add(verb_lower)
                # Flag the 3rd+ occurrence (or all occurrences after the first)
                continue
            alts = VERB_SYNONYMS.get(verb_lower, DEFAULT_SYNONYMS)
            alt_verb = alts[0]
            suggested = re.sub(r"^[A-Za-z-]+\b", alt_verb, sentence, count=1)
            findings.append({
                "rule_id": "repeated_opening_verb",
                "rule_name": "Repeated Opening Verb",
                "line_number": line_no,
                "original_sentence": sentence,
                "matched_text": sentence.split()[0],
                "explanation": f"Opening verb '{sentence.split()[0]}' is repeated {verb_counts[verb_lower]} times. Vary your action verbs.",
                "suggested_replacement": suggested,
            })

    counts_by_rule = {r["rule_id"]: 0 for r in RULES_CATALOG}
    for f in findings:
        counts_by_rule[f["rule_id"]] = counts_by_rule.get(f["rule_id"], 0) + 1

    return {
        "success": True,
        "is_clean": len(findings) == 0,
        "total_findings": len(findings),
        "counts_by_rule": counts_by_rule,
        "findings": findings,
        "rules_catalog": RULES_CATALOG,
    }
