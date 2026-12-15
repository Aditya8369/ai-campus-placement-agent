"""
Resume Language Detection Service (#1238)
Detects the primary natural language and script of extracted resume text
using a lightweight, offline, pure-Python check (no external API calls).

Features:
- Pure Python script & stop-word/keyword ratio analysis (no heavy dependencies).
- Avoids false positives on English resumes containing short non-English phrases
  (e.g. candidate names or city names) or very short text snippets.
- Signals `requires_confirmation=True` only when most of the extracted text is
  non-English, so callers can warn the student and ask to continue or cancel.
"""

import logging
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Language common stop-word corpora and resume markers
LANGUAGE_PROFILES = {
    "en": {
        "name": "English",
        "supported": True,
        "keywords": {
            "the", "and", "in", "of", "to", "with", "for", "from", "by", "on", "as", "is", "are",
            "was", "were", "have", "has", "experience", "education", "skills", "projects", "work",
            "university", "college", "summary", "technologies", "responsibilities", "developed",
            "managed", "engineering", "bachelor", "master", "internship", "developer", "built",
            "achievements", "certifications", "software", "designed", "implemented", "system",
            "database", "python", "programming", "led", "team", "project", "degree", "gpa", "cgpa",
        },
    },
    "es": {
        "name": "Spanish",
        "supported": False,
        "keywords": {
            "experiencia", "educación", "educacion", "habilidades", "proyectos", "trabajo",
            "universidad", "resumen", "tecnologías", "tecnologias", "responsabilidades",
            "desarrollado", "ingeniería", "ingenieria", "licenciatura", "pasantía", "pasantia",
            "desarrollador", "sistemas", "conocimientos", "certificaciones", "laboral",
            "curriculum", "perfil", "datos", "empresa", "puesto", "idiomas",
        },
    },
    "fr": {
        "name": "French",
        "supported": False,
        "keywords": {
            "expérience", "experience", "formation", "compétences", "competences", "projets",
            "université", "universite", "résumé", "resume", "responsabilités", "developpeur",
            "développeur", "ingénierie", "ingenierie", "stage", "diplôme", "diplome",
            "professionnelle", "connaissances", "gestion", "langues", "centre", "interet",
            "avec", "pour", "dans", "logiciel",
        },
    },
    "de": {
        "name": "German",
        "supported": False,
        "keywords": {
            "berufserfahrung", "ausbildung", "kenntnisse", "fähigkeiten", "faehigkeiten",
            "projekte", "studium", "universität", "universitaet", "verantwortlichkeiten",
            "ingenieurwesen", "abschluss", "praktikum", "lebenslauf", "qualifikationen",
            "werdegang", "sprachen", "informatik", "und", "mit", "für", "fur",
        },
    },
    "hi_translit": {
        "name": "Hindi (Transliterated)",
        "supported": False,
        "keywords": {
            "kaam", "anubhav", "shiksha", "pariyojana", "pariyoina", "yogyata", "vidyalay",
            "karyalay", "pariksha", "pramanpatra", "takniki", "gyan", "vishwavidyalaya",
            "karya", "kaushal", "bhasha", "biodata",
        },
    },
}

NON_LATIN_SCRIPTS: Tuple[Tuple[str, re.Pattern], ...] = (
    ("Hindi / Devanagari", re.compile(r"[\u0900-\u097F]")),
    ("Bengali", re.compile(r"[\u0980-\u09FF]")),
    ("Gurmukhi / Punjabi", re.compile(r"[\u0A00-\u0A7F]")),
    ("Gujarati", re.compile(r"[\u0A80-\u0AFF]")),
    ("Tamil", re.compile(r"[\u0B80-\u0BFF]")),
    ("Telugu", re.compile(r"[\u0C00-\u0C7F]")),
    ("Kannada", re.compile(r"[\u0C80-\u0CFF]")),
    ("Malayalam", re.compile(r"[\u0D00-\u0D7F]")),
    ("Cyrillic / Russian", re.compile(r"[\u0400-\u04FF]")),
    ("Arabic", re.compile(r"[\u0600-\u06FF]")),
    ("Chinese / Japanese / Korean (CJK)", re.compile(r"[\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]")),
)

NON_LATIN_WORD_RE = re.compile(
    r"[\u0900-\u0D7F\u0400-\u04FF\u0600-\u06FF\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]{2,}"
)
LATIN_LETTER_RE = re.compile(r"[A-Za-z\u00C0-\u024F]")

MIN_WORDS_FOR_CONFIRMATION = 12
MIN_NON_LATIN_LETTERS_FOR_CONFIRMATION = 20
NON_ENGLISH_DOMINANCE_THRESHOLD = 0.50


class ResumeLanguageDetector:
    """Offline service to analyze resume text and detect natural languages & scripts."""

    def __init__(self):
        self.profiles = LANGUAGE_PROFILES

    def _tokenize(self, text: str) -> List[str]:
        """Normalize and tokenize Latin words into lowercase word tokens."""
        if not text:
            return []
        cleaned = unicodedata.normalize("NFKD", text.lower())
        return re.findall(r"\b[a-z0-9_-]{2,}\b", cleaned)

    def _analyze_scripts(self, text: str) -> Dict[str, Any]:
        """
        Count Latin vs non-Latin alphabetic characters and detect whether non-Latin
        script forms the majority of the text (ignoring short phrases like a name).
        """
        if not text:
            return {
                "latin_letters": 0,
                "non_latin_letters": 0,
                "total_letters": 0,
                "non_latin_ratio": 0.0,
                "dominant_script": None,
                "non_latin_words": 0,
            }

        latin_letters = len(LATIN_LETTER_RE.findall(text))
        script_counts: Dict[str, int] = {}
        total_non_latin = 0

        for script_name, pattern in NON_LATIN_SCRIPTS:
            count = len(pattern.findall(text))
            if count > 0:
                script_counts[script_name] = count
                total_non_latin += count

        total_letters = latin_letters + total_non_latin
        non_latin_ratio = (total_non_latin / total_letters) if total_letters > 0 else 0.0
        dominant_script = (
            max(script_counts, key=script_counts.get)
            if script_counts
            else None
        )
        non_latin_words = len(NON_LATIN_WORD_RE.findall(text))

        return {
            "latin_letters": latin_letters,
            "non_latin_letters": total_non_latin,
            "total_letters": total_letters,
            "non_latin_ratio": round(non_latin_ratio, 3),
            "dominant_script": dominant_script,
            "non_latin_words": non_latin_words,
        }

    def _check_script(self, text: str) -> Optional[str]:
        """
        Return the non-Latin script name only when non-Latin script accounts for
        most of the resume characters (so an English resume with a short non-Latin
        name/phrase does not trigger non-Latin detection).
        """
        script_info = self._analyze_scripts(text)
        if not script_info["dominant_script"]:
            return None
        if (
            script_info["non_latin_letters"] >= MIN_NON_LATIN_LETTERS_FOR_CONFIRMATION
            and script_info["non_latin_ratio"] >= NON_ENGLISH_DOMINANCE_THRESHOLD
        ):
            return script_info["dominant_script"]
        return None

    def detect_garbled_text(self, text: str) -> Dict[str, Any]:
        """
        Detect garbled text typically caused by broken PDF font encoding or ToUnicode CMap issues.
        Returns a dictionary with ``is_garbled``, ``garbled_ratio``, and ``reasons``.
        """
        if not text or not text.strip():
            return {"is_garbled": False, "garbled_ratio": 0.0, "reasons": []}

        reasons: List[str] = []
        non_ws = re.sub(r"\s+", "", text)
        total_chars = len(non_ws)
        if total_chars == 0:
            return {"is_garbled": False, "garbled_ratio": 0.0, "reasons": []}

        # 1. PDF CID glyph artifacts: (cid:123)
        cid_matches = re.findall(r"\(cid:\d+\)", text, flags=re.IGNORECASE)
        if len(cid_matches) >= 3:
            reasons.append("unresolved_cid_glyphs")

        # 2. Replacement characters (\ufffd) or Private Use Area glyphs (\ue000-\uf8ff)
        bad_unicode = len(re.findall(r"[\ufffd\ue000-\uf8ff\u25a0-\u25ff]", non_ws))
        # 3. Control characters (excluding standard whitespace)
        ctrl_chars = sum(
            1 for ch in text if unicodedata.category(ch) == "Cc" and ch not in ("\n", "\r", "\t")
        )
        # 4. Classic UTF-8/Latin-1 mojibake sequences
        mojibake_hits = len(re.findall(r"(?:Ã.|â€.|Â[^\s])", text))

        corrupted_score = bad_unicode + ctrl_chars + (len(cid_matches) * 3) + (mojibake_hits * 2)
        garbled_ratio = round(min(1.0, corrupted_score / max(1, total_chars)), 3)

        if bad_unicode >= 3 or (total_chars >= 20 and bad_unicode / total_chars >= 0.05):
            reasons.append("replacement_or_pua_characters")
        if ctrl_chars >= 3:
            reasons.append("control_characters")
        if mojibake_hits >= 3:
            reasons.append("mojibake_encoding")

        # 5. Extremely low readable word ratio for non-empty Latin-like extracted text
        if not self._check_script(text) and total_chars >= 30:
            alpha_words = re.findall(r"\b[A-Za-z]{2,}\b", text)
            alpha_word_chars = sum(len(w) for w in alpha_words)
            if alpha_word_chars / total_chars < 0.25:
                reasons.append("low_readable_word_ratio")

        is_garbled = bool(reasons)
        return {
            "is_garbled": is_garbled,
            "garbled_ratio": garbled_ratio,
            "reasons": reasons,
        }

    def analyze_language_distribution(self, resume_text: str) -> Dict[str, Any]:
        """Calculate match counts and percentages across monitored languages."""
        tokens = self._tokenize(resume_text)
        token_set = set(tokens)
        distribution: Dict[str, int] = {}
        total_matched = 0

        for code, profile in self.profiles.items():
            matched = len(token_set.intersection(profile["keywords"]))
            distribution[code] = matched
            total_matched += matched

        relative_breakdown: Dict[str, float] = {}
        for code, count in distribution.items():
            pct = round((count / total_matched * 100), 1) if total_matched > 0 else 0.0
            relative_breakdown[code] = pct

        return {
            "total_tokens": len(tokens),
            "keyword_hits": distribution,
            "relative_percentages": relative_breakdown,
        }

    def detect_language(self, resume_text: str) -> Dict[str, Any]:
        """
        Analyze resume text offline and return detected language, script share,
        `requires_warning`, and `requires_confirmation` (True only when most of
        the resume text is non-English).
        """
        if not resume_text or not resume_text.strip():
            result = {
                "detected_code": "unknown",
                "detected_language": "Unknown / Empty",
                "is_supported": False,
                "is_mixed": False,
                "is_garbled": False,
                "confidence": 0.0,
                "requires_warning": True,
                "requires_confirmation": False,
                "is_mostly_non_english": False,
                "non_english_ratio": 0.0,
                "distribution": {},
                "message": "The resume appears empty or could not be parsed into text.",
                "recommendation": "Please upload a readable resume containing text in English.",
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        script_info = self._analyze_scripts(resume_text)
        tokens = self._tokenize(resume_text)
        total_words = len(tokens) + script_info["non_latin_words"]

        # 1. Check whether non-Latin script dominates (>= 50% of alphabetic chars & non-trivial length)
        dominant_script = self._check_script(resume_text)
        if dominant_script:
            ratio = script_info["non_latin_ratio"]
            return {
                "detected_code": "non_latin",
                "detected_language": dominant_script,
                "is_supported": False,
                "confidence": round(max(0.85, min(0.99, ratio)), 2),
                "requires_warning": True,
                "requires_confirmation": True,
                "is_mostly_non_english": True,
                "non_english_ratio": ratio,
                "distribution": {
                    "script": dominant_script,
                    "non_latin_ratio": ratio,
                },
                "message": (
                    f"Most of this resume is written in {dominant_script}, not English."
                ),
                "recommendation": (
                    "The ATS scorer and keyword matcher are designed primarily for English resumes. "
                    "Running analysis anyway may result in a low score and misleading skill gaps."
                ),
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        # 2. Very short text (e.g. a short name, single header, or brief non-English phrase)
        # Keep legacy `requires_warning=True` for empty/tiny inputs without triggering
        # the non-English confirmation dialog (`requires_confirmation=False`).
        if len(tokens) < 15:
            return {
                "detected_code": "en",
                "detected_language": "English (Low Content)",
                "is_supported": True,
                "is_mixed": False,
                "is_garbled": False,
                "confidence": 0.40,
                "requires_warning": True,
                "requires_confirmation": False,
                "is_mostly_non_english": False,
                "non_english_ratio": script_info["non_latin_ratio"],
                "distribution": {"non_latin_ratio": script_info["non_latin_ratio"]},
                "message": "The resume has very few words to reliably verify language.",
                "recommendation": "Ensure your resume has adequate detail including sections for Education, Skills, and Projects.",
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        token_set = set(tokens)
        unique_scores: Dict[str, int] = {}
        occurrence_scores: Dict[str, int] = {}
        for code, profile in self.profiles.items():
            kws = profile["keywords"]
            unique_scores[code] = len(token_set.intersection(kws))
            occurrence_scores[code] = sum(1 for tok in tokens if tok in kws)

        best_code = max(
            self.profiles.keys(),
            key=lambda c: (unique_scores[c], occurrence_scores[c]),
        )
        best_match_count = unique_scores[best_code]
        dist = self.analyze_language_distribution(resume_text)
        confidence = min(
            round(best_match_count / max(1, len(self.profiles[best_code]["keywords"])), 2),
            1.0,
        )

        # Fallback to English when no non-English markers clearly win
        if best_match_count == 0:
            result = {
                "detected_code": "en",
                "detected_language": "English (Default)",
                "is_supported": True,
                "is_mixed": False,
                "is_garbled": False,
                "confidence": 0.50,
                "requires_warning": False,
                "requires_confirmation": False,
                "is_mostly_non_english": False,
                "non_english_ratio": script_info["non_latin_ratio"],
                "distribution": dist["relative_percentages"],
                "message": "Language verified as standard English format.",
                "recommendation": "No action needed. You can proceed to placement analysis.",
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        best_profile = self.profiles[best_code]
        is_supported = best_profile["supported"]
        lang_name = best_profile["name"]

        if is_supported:
            result = {
                "detected_code": best_code,
                "detected_language": lang_name,
                "is_supported": True,
                "is_mixed": False,
                "is_garbled": False,
                "confidence": max(confidence, 0.65),
                "requires_warning": False,
                "requires_confirmation": False,
                "is_mostly_non_english": False,
                "non_english_ratio": script_info["non_latin_ratio"],
                "distribution": dist["relative_percentages"],
                "message": "Resume language verified as English. Ready for full evaluation.",
                "recommendation": "All placement assessment agents fully support this language.",
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        # Non-English Latin language detected; compute share vs English keywords
        en_occ = occurrence_scores.get("en", 0)
        non_en_occ = occurrence_scores.get(best_code, 0)
        matched_total = en_occ + non_en_occ
        latin_non_english_ratio = round(
            (non_en_occ / matched_total) if matched_total > 0 else 1.0,
            3,
        )
        mostly_non_english = (
            total_words >= MIN_WORDS_FOR_CONFIRMATION
            and non_en_occ > en_occ
            and best_match_count >= 2
        )

        return {
            "detected_code": best_code,
            "detected_language": lang_name,
            "is_supported": False,
            "confidence": max(confidence, 0.60),
            "requires_warning": True,
            "requires_confirmation": mostly_non_english,
            "is_mostly_non_english": mostly_non_english,
            "non_english_ratio": max(latin_non_english_ratio, script_info["non_latin_ratio"]),
            "distribution": dist["relative_percentages"],
            "message": (
                f"The resume appears to be written mostly in {lang_name}. Campus placement "
                "ATS scoring and keyword matching are calibrated primarily for English resumes."
            ),
            "recommendation": (
                "For highest scoring accuracy and ATS keyword matching, submitting your resume in English is "
                "strongly advised. You may still continue with evaluation or cancel now."
            ),
        }


resume_language_detector = ResumeLanguageDetector()


def assess_resume_language(resume_text: str) -> Dict[str, Any]:
    """
    Lightweight, offline check used before starting analysis to decide whether
    most of the extracted resume text is non-English and needs student confirmation.
    Does not make external network requests or persist anything.
    """
    return resume_language_detector.detect_language(resume_text)
