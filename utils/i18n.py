"""
Internationalization (i18n) and Multilingual Localization Engine (#214, #740).
Loads localized message catalogs from separate JSON files under `locales/`
with English (`en.json`) as the fallback.

Supported languages include English, Hindi, Telugu, major Indian state
languages (Tamil, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi,
Odia), and Spanish.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"
DEFAULT_LOCALE = "en"

LOCALE_NAMES: Dict[str, str] = {
    "en": "English",
    "hi": "हिन्दी (Hindi)",
    "te": "తెలుగు (Telugu)",
    "ta": "தமிழ் (Tamil)",
    "kn": "ಕನ್ನಡ (Kannada)",
    "ml": "മലയാളം (Malayalam)",
    "mr": "मराठी (Marathi)",
    "bn": "বাংলা (Bengali)",
    "gu": "ગુજરાતી (Gujarati)",
    "pa": "ਪੰਜਾਬੀ (Punjabi)",
    "or": "ଓଡ଼ିଆ (Odia)",
    "es": "Español (Spanish)",
}

AI_LANGUAGE_NAMES: Dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "te": "Telugu",
    "ta": "Tamil",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
    "bn": "Bengali",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "or": "Odia",
    "es": "Spanish",
}


def load_locale_catalogs(locales_dir: Optional[Path] = None) -> Dict[str, Dict[str, str]]:
    """
    Loads per-language JSON files from `locales/`.
    Any new `<lang>.json` file dropped into `locales/` is discovered automatically.
    """
    base_dir = Path(locales_dir) if locales_dir else LOCALES_DIR
    catalogs: Dict[str, Dict[str, str]] = {}

    if not base_dir.is_dir():
        logger.warning(f"Locales directory not found at {base_dir}")
        return {DEFAULT_LOCALE: {}}

    for file_path in sorted(base_dir.glob("*.json")):
        code = file_path.stem.strip().lower()
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                catalogs[code] = {str(k): str(v) for k, v in data.items()}
        except Exception as exc:
            logger.warning(f"Failed to load locale file {file_path}: {exc}")

    if DEFAULT_LOCALE not in catalogs:
        catalogs[DEFAULT_LOCALE] = {}

    return catalogs


TRANSLATION_CATALOG: Dict[str, Dict[str, str]] = load_locale_catalogs()
SUPPORTED_LOCALES: List[str] = [
    code for code in LOCALE_NAMES.keys() if code in TRANSLATION_CATALOG
] + [
    code for code in sorted(TRANSLATION_CATALOG.keys()) if code not in LOCALE_NAMES
]


def reload_locales(locales_dir: Optional[Path] = None) -> Dict[str, Dict[str, str]]:
    """Reloads locale JSON files from disk and refreshes SUPPORTED_LOCALES."""
    global TRANSLATION_CATALOG, SUPPORTED_LOCALES
    TRANSLATION_CATALOG = load_locale_catalogs(locales_dir=locales_dir)
    SUPPORTED_LOCALES = [
        code for code in LOCALE_NAMES.keys() if code in TRANSLATION_CATALOG
    ] + [
        code for code in sorted(TRANSLATION_CATALOG.keys()) if code not in LOCALE_NAMES
    ]
    return TRANSLATION_CATALOG


def get_translation(
    key: str,
    locale: Optional[str] = None,
    default: Optional[str] = None,
    **kwargs,
) -> str:
    """
    Retrieves the translated text for a specified dictionary key and locale (#214, #740).
    Falls back to English (`en.json`) if key is missing in the chosen locale,
    and returns `default` (or `key`) if not in English.
    """
    norm_locale = (locale or DEFAULT_LOCALE).strip().lower()
    if norm_locale not in TRANSLATION_CATALOG:
        norm_locale = DEFAULT_LOCALE

    locale_dict = TRANSLATION_CATALOG.get(norm_locale, {})
    fallback_dict = TRANSLATION_CATALOG.get(DEFAULT_LOCALE, {})

    if key in locale_dict:
        template_str = locale_dict[key]
    elif key in fallback_dict:
        template_str = fallback_dict[key]
    else:
        template_str = default if default is not None else key

    if kwargs:
        try:
            return template_str.format(**kwargs)
        except Exception:
            return template_str

    return template_str


def get_all_translations_for_locale(locale: Optional[str] = None) -> Dict[str, str]:
    """
    Returns the complete key-value catalog for a locale merged over the English fallback.
    """
    norm_locale = (locale or DEFAULT_LOCALE).strip().lower()
    if norm_locale not in TRANSLATION_CATALOG:
        norm_locale = DEFAULT_LOCALE

    merged = dict(TRANSLATION_CATALOG.get(DEFAULT_LOCALE, {}))
    merged.update(TRANSLATION_CATALOG.get(norm_locale, {}))
    return merged


def get_ai_language_instruction(locale: Optional[str] = None) -> str:
    """
    Builds a model system instruction directive telling the AI to reply in the
    selected language while keeping technical terms and skill names in English.
    Returns empty string for English.
    """
    norm_locale = (locale or DEFAULT_LOCALE).strip().lower()
    if norm_locale == DEFAULT_LOCALE or norm_locale not in TRANSLATION_CATALOG:
        return ""

    lang_name = AI_LANGUAGE_NAMES.get(norm_locale, LOCALE_NAMES.get(norm_locale, norm_locale))
    return (
        f"\nLANGUAGE REQUIREMENT: Write all natural-language feedback, summaries, strengths, "
        f"weaknesses, suggestions, project feedback, experience feedback, and roadmap descriptions "
        f"in {lang_name} ({norm_locale}). Keep all JSON keys, technical terms, programming languages, "
        f"frameworks, tools, and skill names (e.g., Python, React, Docker, SQL, ATS) in English."
    )
