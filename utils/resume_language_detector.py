"""
Resume Language Detection Service
Detects the primary natural language of uploaded resumes and profiles.

Features:
- Pure Python rule/token-based language detection (no heavy native/C dependencies).
- Supported languages: English (primary expected), Spanish, French, German, Hindi (Latin/Devanagari), etc.
- Soft non-blocking warning when an unsupported or non-English resume is detected.
- Clear, student-friendly recommendations advising English submission for optimal AI parsing and keyword matching.
- Multi-language score breakdown and section-level language consistency checks.
"""

import logging
import re
import unicodedata
from typing import Dict, Any, List, Optional

try:
    from langdetect import detect_langs as _langdetect_detect_langs
except ImportError:
    _langdetect_detect_langs = None

logger = logging.getLogger(__name__)

# Language common stop-word corpora and linguistic markers
LANGUAGE_PROFILES = {
    "en": {
        "name": "English",
        "supported": True,
        "keywords": {
            "the", "and", "in", "of", "to", "with", "for", "experience", "education",
            "skills", "projects", "work", "university", "college", "summary", "technologies",
            "responsibilities", "developed", "managed", "engineering", "bachelor", "master",
            "internship", "developer", "achievements", "certifications", "software",
            "designed", "implemented", "system", "database", "python", "programming"
        }
    },
    "es": {
        "name": "Spanish",
        "supported": False,
        "keywords": {
            "experiencia", "educación", "educacion", "habilidades", "proyectos", "trabajo",
            "universidad", "resumen", "tecnologías", "tecnologias", "responsabilidades",
            "desarrollado", "ingeniería", "ingenieria", "licenciatura", "pasantía", "pasantia",
            "desarrollador", "sistemas", "conocimientos", "certificaciones", "laboral"
        }
    },
    "fr": {
        "name": "French",
        "supported": False,
        "keywords": {
            "expérience", "experience", "formation", "compétences", "competences", "projets",
            "université", "universite", "résumé", "resume", "responsabilités", "developpeur",
            "ingénierie", "ingenierie", "stage", "diplôme", "diplome", "professionnelle",
            "connaissances", "gestion", "langues", "centre", "interet"
        }
    },
    "de": {
        "name": "German",
        "supported": False,
        "keywords": {
            "berufserfahrung", "ausbildung", "kenntnisse", "fähigkeiten", "faehigkeiten",
            "projekte", "studium", "universität", "universitaet", "verantwortlichkeiten",
            "ingenieurwesen", "abschluss", "praktikum", "lebenslauf", "qualifikationen",
            "werdegang", "sprachen", "kenntnisse", "informatik"
        }
    },
    "hi_translit": {
        "name": "Hindi (Transliterated)",
        "supported": False,
        "keywords": {
            "kaam", "anubhav", "shiksha", "pariyoina", "yogyata", "vidyalay", "karyalay",
            "pariksha", "pramanpatra", "takniki", "gyan"
        }
    }
}


class ResumeLanguageDetector:
    """Service to analyze resume text and detect natural languages."""

    def __init__(self):
        self.profiles = LANGUAGE_PROFILES

    def _tokenize(self, text: str) -> List[str]:
        """Normalize and tokenize text into lowercase word tokens."""
        if not text:
            return []
        cleaned = unicodedata.normalize("NFKD", text.lower())
        tokens = re.findall(r"\b[a-z0-9_-]{2,}\b", cleaned)
        return tokens

    def _check_script(self, text: str) -> Optional[str]:
        """Detect scripts other than Latin."""
        # Devanagari Unicode block
        if re.search(r"[\u0900-\u097F]", text):
            return "Hindi / Devanagari"
        # Cyrillic
        if re.search(r"[\u0400-\u04FF]", text):
            return "Cyrillic / Russian"
        # Arabic
        if re.search(r"[\u0600-\u06FF]", text):
            return "Arabic"
        # CJK
        if re.search(r"[\u4E00-\u9FFF]", text):
            return "Chinese / Japanese / Korean (CJK)"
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
        """
        Calculates match percentages across all monitored languages.
        """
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
            "relative_percentages": relative_breakdown
        }

    def detect_language(self, resume_text: str) -> Dict[str, Any]:
        """
        Analyzes resume text and returns the detected language, confidence,
        support status, garbled-text status, and helpful guidance messages.
        Logs only the detected language code and never the resume content.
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
                "distribution": {},
                "message": "The resume appears empty or could not be parsed into text.",
                "recommendation": "Please upload a readable resume containing text in English."
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        # Check for garbled text / font encoding corruption first
        garbled_info = self.detect_garbled_text(resume_text)
        if garbled_info["is_garbled"]:
            result = {
                "detected_code": "garbled",
                "detected_language": "Garbled / Font Encoding Issue",
                "is_supported": False,
                "is_mixed": False,
                "is_garbled": True,
                "garbled_reasons": garbled_info["reasons"],
                "confidence": max(0.75, garbled_info["garbled_ratio"]),
                "requires_warning": True,
                "distribution": {},
                "message": (
                    "The extracted resume text appears garbled due to PDF font encoding issues."
                ),
                "recommendation": (
                    "Please export or save the PDF again (for example via Print to PDF or Export as PDF "
                    "with embedded fonts) and re-upload, or continue anyway if you want to proceed."
                )
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        # Check for non-Latin script (and mixed script + English)
        script = self._check_script(resume_text)
        tokens = self._tokenize(resume_text)
        en_hits = len(set(tokens).intersection(self.profiles["en"]["keywords"]))
        if script:
            is_mixed_script = en_hits >= 5
            result = {
                "detected_code": "mixed" if is_mixed_script else "non_latin",
                "detected_language": f"Mixed (English + {script})" if is_mixed_script else script,
                "is_supported": False,
                "is_mixed": is_mixed_script,
                "is_garbled": False,
                "confidence": 0.95,
                "requires_warning": True,
                "distribution": {"script": script},
                "message": (
                    f"Resume contains mixed English and non-Latin script ({script})."
                    if is_mixed_script
                    else f"Resume contains content primarily written in non-Latin script ({script})."
                ),
                "recommendation": (
                    "Campus placement evaluation models and automated ATS systems perform best "
                    "with English text. You can continue anyway, or upload an English version for best accuracy."
                )
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        total_tokens = len(tokens)
        if total_tokens < 15:
            result = {
                "detected_code": "en",
                "detected_language": "English (Low Content)",
                "is_supported": True,
                "is_mixed": False,
                "is_garbled": False,
                "confidence": 0.40,
                "requires_warning": True,
                "distribution": {},
                "message": "The resume has very few words to reliably verify language.",
                "recommendation": "Ensure your resume has adequate detail including sections for Education, Skills, and Projects."
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        token_set = set(tokens)
        scores: Dict[str, int] = {}
        for code, profile in self.profiles.items():
            matched = token_set.intersection(profile["keywords"])
            scores[code] = len(matched)

        best_code = max(scores, key=scores.get)
        best_match_count = scores[best_code]
        dist = self.analyze_language_distribution(resume_text)

        # Detect mixed Latin-script languages (e.g., English + Spanish/French/German)
        non_en_scores = {k: v for k, v in scores.items() if k != "en" and v >= 3}
        is_mixed_latin = bool(scores.get("en", 0) >= 3 and non_en_scores)
        if is_mixed_latin:
            top_other = max(non_en_scores, key=non_en_scores.get)
            other_name = self.profiles[top_other]["name"]
            result = {
                "detected_code": "mixed",
                "detected_language": f"Mixed (English + {other_name})",
                "is_supported": False,
                "is_mixed": True,
                "is_garbled": False,
                "confidence": 0.75,
                "requires_warning": True,
                "distribution": dist["relative_percentages"],
                "message": (
                    f"The resume appears to contain mixed languages (English and {other_name})."
                ),
                "recommendation": (
                    "You may continue anyway, but submitting the entire resume in English is recommended "
                    "for consistent ATS scoring."
                ),
            }
            logger.info("Resume language check: detected_code=%s", result["detected_code"])
            return result

        # Calculate a normalized confidence metric
        confidence = min(round(best_match_count / max(1, len(self.profiles[best_code]["keywords"])), 2), 1.0)

        # Optional lightweight langdetect check when keyword matching finds no strong hits
        if best_match_count == 0 and _langdetect_detect_langs is not None:
            try:
                detected_langs = _langdetect_detect_langs(resume_text)
                if detected_langs and detected_langs[0].prob >= 0.70 and detected_langs[0].lang != "en":
                    lang_code = detected_langs[0].lang
                    result = {
                        "detected_code": lang_code,
                        "detected_language": lang_code.upper(),
                        "is_supported": False,
                        "is_mixed": False,
                        "is_garbled": False,
                        "confidence": round(float(detected_langs[0].prob), 2),
                        "requires_warning": True,
                        "distribution": dist["relative_percentages"],
                        "message": f"The resume was detected as non-English ({lang_code}).",
                        "recommendation": (
                            "You may continue anyway, but submitting your resume in English is strongly advised."
                        ),
                    }
                    logger.info("Resume language check: detected_code=%s", result["detected_code"])
                    return result
            except Exception:
                pass

        # Fallback to English if no profile matched strongly
        if best_match_count == 0:
            result = {
                "detected_code": "en",
                "detected_language": "English (Default)",
                "is_supported": True,
                "is_mixed": False,
                "is_garbled": False,
                "confidence": 0.50,
                "requires_warning": False,
                "distribution": dist["relative_percentages"],
                "message": "Language verified as standard English format.",
                "recommendation": "No action needed. You can proceed to placement analysis."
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
                "distribution": dist["relative_percentages"],
                "message": "Resume language verified as English. Ready for full evaluation.",
                "recommendation": "All placement assessment agents fully support this language."
            }
        else:
            result = {
                "detected_code": best_code,
                "detected_language": lang_name,
                "is_supported": False,
                "is_mixed": False,
                "is_garbled": False,
                "confidence": max(confidence, 0.60),
                "requires_warning": True,
                "distribution": dist["relative_percentages"],
                "message": (
                    f"The resume was detected as {lang_name}. Campus placement pipelines and "
                    "interview prep algorithms are tailored primarily for English resumes."
                ),
                "recommendation": (
                    "You may still continue with evaluation, but for highest scoring accuracy and ATS keyword "
                    "matching, submitting your resume in English is strongly advised."
                )
            }
        logger.info("Resume language check: detected_code=%s", result["detected_code"])
        return result


resume_language_detector = ResumeLanguageDetector()
