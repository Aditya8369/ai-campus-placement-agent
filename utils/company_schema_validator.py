"""
Company JSON Schema and Data Integrity Validator (#855).
========================================================
Validates company profile data structures against formal JSON schema rules,
detects duplicate keys or case-insensitive company names, verifies data types,
ensures non-empty arrays, and checks URL and ISO date formats.

Provides readable, actionable error messages pinpointing:
- Company name
- Field name
- Error description
- Actionable remedy
"""

from __future__ import annotations

import difflib
import json
import re
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Schema definition path
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "data" / "schemas" / "company.schema.json"

# Strict ISO 8601 YYYY-MM-DD
ISO_DATE_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")

REQUIRED_FIELDS: Dict[str, type] = {
    "overview": str,
    "hiring_process": str,
    "technical_rounds": str,
    "hr_rounds": str,
    "frequent_topics": list,
    "required_skills": list,
    "prep_tips": str,
    "eligibility": str,
    "last_updated": str,
    "source": str,
    "source_name": str,
    "source_url": str,
}

OPTIONAL_FIELDS: Dict[str, Any] = {
    "min_cgpa": (int, float),
    "max_backlogs": int,
    "branches": list,
    "eligibility_source": str,
    "is_verified": bool,
    "verification_status": str,
    "verified_by": str,
    "assessment": dict,
}

_ASSESSMENT_ALLOWED_KEYS: Set[str] = {
    "sections",
    "last_verified",
    "source_name",
    "source_url",
    "notes",
}

_ASSESSMENT_SECTION_ALLOWED_KEYS: Set[str] = {
    "name",
    "question_count",
    "duration_minutes",
    "negative_marking",
    "sectional_cutoff",
    "notes",
}

ALLOWED_FIELDS: Set[str] = set(REQUIRED_FIELDS.keys()) | set(OPTIONAL_FIELDS.keys())


class CompanyValidationError:
    """Represents a human-readable validation error for a company profile."""

    def __init__(
        self,
        company: str,
        field: str,
        error_type: str,
        message: str,
        received_value: Any = None,
        remedy: str = "",
    ):
        self.company = company
        self.field = field
        self.error_type = error_type
        self.message = message
        self.received_value = received_value
        self.remedy = remedy

    def __str__(self) -> str:
        parts = [f"[{self.company}] Field '{self.field}': {self.message}"]
        if self.remedy:
            parts.append(f"  -> Remedy: {self.remedy}")
        return "\n".join(parts)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "company": self.company,
            "field": self.field,
            "error_type": self.error_type,
            "message": self.message,
            "received_value": str(self.received_value) if self.received_value is not None else None,
            "remedy": self.remedy,
        }


def check_duplicate_json_keys(json_str: str) -> List[str]:
    """
    Parses JSON text and checks for duplicate keys at any dictionary level.
    Returns a list of duplicate key names found.
    """
    duplicates = []

    def dict_parser(pairs):
        seen = set()
        for key, value in pairs:
            if key in seen:
                duplicates.append(key)
            seen.add(key)
        return dict(pairs)

    json.loads(json_str, object_pairs_hook=dict_parser)
    return duplicates


def is_valid_url(url: Any) -> Tuple[bool, str]:
    """Validates that a URL has a valid http/https scheme and a hostname with domain."""
    if not isinstance(url, str):
        return False, f"Expected string for URL, got {type(url).__name__}"
    clean = url.strip()
    if not clean:
        return False, "URL cannot be empty"
    if any(c in clean for c in (" ", "\t", "\n", "\r")):
        return False, "URL contains illegal whitespace characters"

    try:
        parsed = urllib.parse.urlparse(clean)
    except Exception as exc:
        return False, f"Malformed URL syntax: {exc}"

    if parsed.scheme.lower() not in ("http", "https"):
        return False, f"Invalid scheme '{parsed.scheme}'. URL must start with http:// or https://"

    host = parsed.netloc or parsed.hostname
    if not host:
        return False, "URL is missing a valid domain/host"

    # Host should contain a dot or be localhost
    if "." not in host and host.lower() not in ("localhost", "127.0.0.1"):
        return False, f"Domain '{host}' is missing a top-level domain"

    return True, ""


def validate_companies_data(data: Any, raw_json: Optional[str] = None) -> List[CompanyValidationError]:
    """
    Validates a loaded companies dictionary against all schema requirements.
    Detects:
    - Missing required fields
    - Invalid data types
    - Empty strings or empty lists
    - Duplicate company names (case-insensitive)
    - Duplicate JSON object keys (if raw_json is provided)
    - Invalid date formats (must be YYYY-MM-DD)
    - Invalid URLs (must be http/https with valid domain)
    - Out of range numeric fields (e.g. min_cgpa, max_backlogs)
    """
    errors: List[CompanyValidationError] = []

    # 1. Check duplicate JSON keys if raw string is provided
    if raw_json:
        try:
            dup_keys = check_duplicate_json_keys(raw_json)
            for dk in dup_keys:
                errors.append(
                    CompanyValidationError(
                        company=dk,
                        field="[key]",
                        error_type="duplicate_key",
                        message=f"Duplicate key '{dk}' found in JSON object.",
                        remedy=f"Remove or rename the duplicate '{dk}' entry.",
                    )
                )
        except Exception:
            pass

    if not isinstance(data, dict):
        errors.append(
            CompanyValidationError(
                company="[root]",
                field="[root]",
                error_type="invalid_type",
                message=f"Root of companies.json must be an object/dict, got {type(data).__name__}.",
            )
        )
        return errors

    if len(data) == 0:
        errors.append(
            CompanyValidationError(
                company="[root]",
                field="[root]",
                error_type="empty_database",
                message="companies.json contains no company entries.",
            )
        )
        return errors

    # 2. Case-insensitive duplicate company detection
    seen_names: Dict[str, str] = {}
    for company_name in data.keys():
        norm = company_name.strip().lower()
        if norm in seen_names:
            first_name = seen_names[norm]
            errors.append(
                CompanyValidationError(
                    company=company_name,
                    field="[company_name]",
                    error_type="duplicate_company",
                    message=f"Duplicate company name '{company_name}' matches existing entry '{first_name}' (case-insensitive).",
                    remedy=f"Merge '{company_name}' into '{first_name}' or rename one of them.",
                )
            )
        else:
            seen_names[norm] = company_name

    # 3. Validate each company profile
    for company_name, profile in data.items():
        if not isinstance(profile, dict):
            errors.append(
                CompanyValidationError(
                    company=company_name,
                    field="[entry]",
                    error_type="invalid_type",
                    message=f"Company profile must be a JSON object, got {type(profile).__name__}.",
                    remedy="Structure the company profile as a JSON key-value dictionary.",
                )
            )
            continue

        # Check required fields
        for field_name, expected_type in REQUIRED_FIELDS.items():
            if field_name not in profile:
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field=field_name,
                        error_type="missing_required_field",
                        message=f"Missing required field '{field_name}'.",
                        remedy=f"Add field '{field_name}' with a valid {expected_type.__name__} value.",
                    )
                )
                continue

            val = profile[field_name]

            # Check type
            if not isinstance(val, expected_type):
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field=field_name,
                        error_type="invalid_type",
                        message=f"Field '{field_name}' must be of type {expected_type.__name__}, got {type(val).__name__}.",
                        received_value=val,
                        remedy=f"Change '{field_name}' to a valid {expected_type.__name__}.",
                    )
                )
                continue

            # Check non-empty for strings
            if isinstance(val, str):
                if not val.strip():
                    errors.append(
                        CompanyValidationError(
                            company=company_name,
                            field=field_name,
                            error_type="empty_value",
                            message=f"Field '{field_name}' cannot be an empty or whitespace string.",
                            remedy=f"Provide a descriptive value for '{field_name}'.",
                        )
                    )

            # Check non-empty for lists
            if isinstance(val, list):
                if len(val) == 0:
                    errors.append(
                        CompanyValidationError(
                            company=company_name,
                            field=field_name,
                            error_type="empty_list",
                            message=f"Field '{field_name}' cannot be an empty list.",
                            remedy=f"Add at least one item to '{field_name}'.",
                        )
                    )
                else:
                    for idx, item in enumerate(val):
                        if not isinstance(item, str) or not item.strip():
                            errors.append(
                                CompanyValidationError(
                                    company=company_name,
                                    field=f"{field_name}[{idx}]",
                                    error_type="invalid_list_item",
                                    message=f"Item at index {idx} in '{field_name}' must be a non-empty string.",
                                    received_value=item,
                                    remedy="Ensure all list elements are non-empty strings.",
                                )
                            )

            # Date format validation
            if field_name == "last_updated":
                if not ISO_DATE_REGEX.match(val):
                    errors.append(
                        CompanyValidationError(
                            company=company_name,
                            field="last_updated",
                            error_type="invalid_date_format",
                            message=f"Field 'last_updated' value '{val}' is not a valid ISO 8601 date (YYYY-MM-DD).",
                            received_value=val,
                            remedy="Format the date as YYYY-MM-DD (e.g. '2026-11-20').",
                        )
                    )
                else:
                    try:
                        datetime.strptime(val, "%Y-%m-%d")
                    except ValueError as date_exc:
                        errors.append(
                            CompanyValidationError(
                                company=company_name,
                                field="last_updated",
                                error_type="invalid_date_format",
                                message=f"Field 'last_updated' value '{val}' is not a valid calendar date: {date_exc}.",
                                received_value=val,
                                remedy="Use a valid calendar date in YYYY-MM-DD format.",
                            )
                        )

            # URL validation
            if field_name == "source_url":
                is_valid, reason = is_valid_url(val)
                if not is_valid:
                    errors.append(
                        CompanyValidationError(
                            company=company_name,
                            field="source_url",
                            error_type="invalid_url",
                            message=f"Invalid URL in 'source_url': {reason}",
                            received_value=val,
                            remedy="Provide a valid HTTP or HTTPS URL (e.g. 'https://careers.company.com').",
                        )
                    )

        # Reject unknown or misspelled fields (additionalProperties: false)
        for field_name in profile.keys():
            if field_name not in ALLOWED_FIELDS:
                matches = difflib.get_close_matches(field_name, sorted(ALLOWED_FIELDS), n=1, cutoff=0.6)
                hint = f" Did you mean '{matches[0]}'?" if matches else ""
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field=field_name,
                        error_type="unknown_field",
                        message=f"Unknown or misspelled field '{field_name}' is not allowed by company.schema.json.{hint}",
                        received_value=profile[field_name],
                        remedy=(
                            f"Rename '{field_name}' to '{matches[0]}' or remove unsupported properties."
                            if matches
                            else "Remove unsupported properties or check data/schemas/company.schema.json."
                        ),
                    )
                )

        # Optional fields validation
        for field_name, expected_type in OPTIONAL_FIELDS.items():
            if field_name not in profile or profile[field_name] is None:
                continue

            val = profile[field_name]
            is_invalid_num_bool = expected_type in ((int, float), int) and isinstance(val, bool)
            if is_invalid_num_bool or not isinstance(val, expected_type):
                expected_name = (
                    "number" if expected_type == (int, float) else expected_type.__name__
                )
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field=field_name,
                        error_type="invalid_type",
                        message=f"Optional field '{field_name}' must be {expected_name}, got {type(val).__name__}.",
                        received_value=val,
                    )
                )
                continue

            if field_name == "min_cgpa" and not (0 <= val <= 10):
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field="min_cgpa",
                        error_type="out_of_range",
                        message=f"min_cgpa must be between 0.0 and 10.0, got {val}.",
                        received_value=val,
                    )
                )

            if field_name == "max_backlogs" and val < 0:
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field="max_backlogs",
                        error_type="out_of_range",
                        message=f"max_backlogs cannot be negative, got {val}.",
                        received_value=val,
                    )
                )

            if field_name == "branches" and isinstance(val, list):
                if len(val) == 0:
                    errors.append(
                        CompanyValidationError(
                            company=company_name,
                            field="branches",
                            error_type="empty_list",
                            message="branches cannot be an empty list when specified.",
                        )
                    )
                else:
                    for idx, item in enumerate(val):
                        if not isinstance(item, str) or not item.strip():
                            errors.append(
                                CompanyValidationError(
                                    company=company_name,
                                    field=f"branches[{idx}]",
                                    error_type="invalid_list_item",
                                    message=f"Item at index {idx} in 'branches' must be a non-empty string.",
                                    received_value=item,
                                )
                            )

            if field_name == "verification_status" and val not in ("verified", "pending", "unverified"):
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field="verification_status",
                        error_type="invalid_enum",
                        message=f"verification_status must be one of ['verified', 'pending', 'unverified'], got '{val}'.",
                        received_value=val,
                    )
                )

        if "assessment" in profile and profile["assessment"] is not None:
            _validate_assessment_block(company_name, profile["assessment"], errors)

    return errors


def _validate_positive_int_or_none(
    company_name: str,
    field_path: str,
    val: Any,
    errors: List[CompanyValidationError],
) -> None:
    """Validate optional positive integer count/duration without confusing bool for int."""
    if val is None:
        return
    if isinstance(val, bool) or not isinstance(val, int):
        errors.append(
            CompanyValidationError(
                company=company_name,
                field=field_path,
                error_type="invalid_type",
                message=f"Field '{field_path}' must be an integer or null, got {type(val).__name__}.",
                received_value=val,
                remedy=f"Use a positive integer (e.g. 30) or null if unknown for '{field_path}'.",
            )
        )
        return
    if val < 1:
        errors.append(
            CompanyValidationError(
                company=company_name,
                field=field_path,
                error_type="out_of_range",
                message=f"Field '{field_path}' must be >= 1, got {val}.",
                received_value=val,
                remedy=f"Provide a positive integer >= 1 or null if unknown for '{field_path}'.",
            )
        )


def _validate_bool_or_none(
    company_name: str,
    field_path: str,
    val: Any,
    errors: List[CompanyValidationError],
) -> None:
    """Validate optional boolean flag where null explicitly represents unknown."""
    if val is None:
        return
    if not isinstance(val, bool):
        errors.append(
            CompanyValidationError(
                company=company_name,
                field=field_path,
                error_type="invalid_type",
                message=f"Field '{field_path}' must be a boolean or null, got {type(val).__name__}.",
                received_value=val,
                remedy=f"Use true, false, or null if unknown for '{field_path}'.",
            )
        )


def _validate_assessment_block(
    company_name: str,
    assessment: Any,
    errors: List[CompanyValidationError],
) -> None:
    """Validate the optional structured online assessment pattern block (#1216)."""
    if not isinstance(assessment, dict):
        return  # Type error already recorded by OPTIONAL_FIELDS check

    unknown_top = sorted(set(assessment.keys()) - _ASSESSMENT_ALLOWED_KEYS)
    for bad_key in unknown_top:
        errors.append(
            CompanyValidationError(
                company=company_name,
                field=f"assessment.{bad_key}",
                error_type="unexpected_field",
                message=f"Unexpected field '{bad_key}' in assessment block.",
                received_value=assessment.get(bad_key),
                remedy=f"Allowed assessment keys are: {sorted(_ASSESSMENT_ALLOWED_KEYS)}.",
            )
        )

    # Required: last_verified (valid ISO YYYY-MM-DD calendar date)
    last_verified = assessment.get("last_verified")
    if not isinstance(last_verified, str) or not last_verified.strip():
        errors.append(
            CompanyValidationError(
                company=company_name,
                field="assessment.last_verified",
                error_type="missing_required_field",
                message="Assessment block requires 'last_verified' in YYYY-MM-DD format.",
                received_value=last_verified,
                remedy="Set assessment.last_verified to an ISO date string like '2026-10-18'.",
            )
        )
    elif not ISO_DATE_REGEX.match(last_verified):
        errors.append(
            CompanyValidationError(
                company=company_name,
                field="assessment.last_verified",
                error_type="invalid_date_format",
                message=f"assessment.last_verified '{last_verified}' must use YYYY-MM-DD format.",
                received_value=last_verified,
            )
        )
    else:
        try:
            datetime.strptime(last_verified, "%Y-%m-%d")
        except ValueError:
            errors.append(
                CompanyValidationError(
                    company=company_name,
                    field="assessment.last_verified",
                    error_type="invalid_date_format",
                    message=f"assessment.last_verified '{last_verified}' is not a valid calendar date.",
                    received_value=last_verified,
                )
            )

    # Required: source_url (valid http/https URL)
    source_url = assessment.get("source_url")
    if not isinstance(source_url, str) or not source_url.strip():
        errors.append(
            CompanyValidationError(
                company=company_name,
                field="assessment.source_url",
                error_type="missing_required_field",
                message="Assessment block requires a non-empty 'source_url'.",
                received_value=source_url,
            )
        )
    else:
        ok, reason = is_valid_url(source_url)
        if not ok:
            errors.append(
                CompanyValidationError(
                    company=company_name,
                    field="assessment.source_url",
                    error_type="invalid_url",
                    message=f"Invalid URL in 'assessment.source_url': {reason}",
                    received_value=source_url,
                )
            )

    # Optional strings on assessment
    for opt_str_field in ("source_name", "notes"):
        if opt_str_field in assessment and assessment[opt_str_field] is not None:
            sval = assessment[opt_str_field]
            if not isinstance(sval, str) or not sval.strip():
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field=f"assessment.{opt_str_field}",
                        error_type="invalid_type",
                        message=f"assessment.{opt_str_field} must be a non-empty string or null.",
                        received_value=sval,
                    )
                )

    # Required: sections (non-empty list of section dicts)
    sections = assessment.get("sections")
    if not isinstance(sections, list) or len(sections) == 0:
        errors.append(
            CompanyValidationError(
                company=company_name,
                field="assessment.sections",
                error_type="empty_list" if isinstance(sections, list) else "invalid_type",
                message="assessment.sections must be a non-empty list of section objects.",
                received_value=sections,
                remedy="Add at least one section with a 'name' field.",
            )
        )
        return

    for idx, sec in enumerate(sections):
        prefix = f"assessment.sections[{idx}]"
        if not isinstance(sec, dict):
            errors.append(
                CompanyValidationError(
                    company=company_name,
                    field=prefix,
                    error_type="invalid_type",
                    message=f"{prefix} must be a JSON object.",
                    received_value=sec,
                )
            )
            continue

        bad_sec_keys = sorted(set(sec.keys()) - _ASSESSMENT_SECTION_ALLOWED_KEYS)
        for bad_key in bad_sec_keys:
            errors.append(
                CompanyValidationError(
                    company=company_name,
                    field=f"{prefix}.{bad_key}",
                    error_type="unexpected_field",
                    message=f"Unexpected field '{bad_key}' in {prefix}.",
                    received_value=sec.get(bad_key),
                )
            )

        sec_name = sec.get("name")
        if not isinstance(sec_name, str) or not sec_name.strip():
            errors.append(
                CompanyValidationError(
                    company=company_name,
                    field=f"{prefix}.name",
                    error_type="missing_required_field" if "name" not in sec else "empty_value",
                    message=f"{prefix}.name must be a non-empty string.",
                    received_value=sec_name,
                )
            )

        _validate_positive_int_or_none(company_name, f"{prefix}.question_count", sec.get("question_count"), errors)
        _validate_positive_int_or_none(company_name, f"{prefix}.duration_minutes", sec.get("duration_minutes"), errors)
        _validate_bool_or_none(company_name, f"{prefix}.negative_marking", sec.get("negative_marking"), errors)
        _validate_bool_or_none(company_name, f"{prefix}.sectional_cutoff", sec.get("sectional_cutoff"), errors)

        if "notes" in sec and sec["notes"] is not None:
            s_notes = sec["notes"]
            if not isinstance(s_notes, str) or not s_notes.strip():
                errors.append(
                    CompanyValidationError(
                        company=company_name,
                        field=f"{prefix}.notes",
                        error_type="invalid_type",
                        message=f"{prefix}.notes must be a non-empty string or null.",
                        received_value=s_notes,
                    )
                )


def normalize_assessment_pattern(
    raw_assessment: Any,
    default_source_name: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Normalize an optional online assessment pattern block for UI/API rendering (#1216).
    Preserves `None` for unconfirmed counts, durations, negative marking, and cutoffs
    so callers display explicit unknown markers instead of guessing.
    """
    if not isinstance(raw_assessment, dict):
        return None
    raw_sections = raw_assessment.get("sections")
    if not isinstance(raw_sections, list) or len(raw_sections) == 0:
        return None

    sections: List[Dict[str, Any]] = []
    for sec in raw_sections:
        if not isinstance(sec, dict):
            continue
        name = str(sec.get("name") or "").strip()
        if not name:
            continue
        q_count = sec.get("question_count")
        dur_min = sec.get("duration_minutes")
        neg = sec.get("negative_marking")
        cutoff = sec.get("sectional_cutoff")
        sec_notes = (
            str(sec.get("notes")).strip()
            if sec.get("notes") is not None and str(sec.get("notes")).strip()
            else None
        )

        sections.append(
            {
                "name": name,
                "question_count": q_count if (isinstance(q_count, int) and not isinstance(q_count, bool) and q_count > 0) else None,
                "duration_minutes": dur_min if (isinstance(dur_min, int) and not isinstance(dur_min, bool) and dur_min > 0) else None,
                "negative_marking": neg if isinstance(neg, bool) else None,
                "sectional_cutoff": cutoff if isinstance(cutoff, bool) else None,
                "notes": sec_notes,
            }
        )

    if not sections:
        return None

    raw_last_verified = str(raw_assessment.get("last_verified") or "").strip() or None
    last_verified_display = "Date unconfirmed"
    if raw_last_verified:
        try:
            last_verified_display = datetime.strptime(raw_last_verified, "%Y-%m-%d").strftime("%B %d, %Y")
        except ValueError:
            last_verified_display = raw_last_verified

    raw_url = raw_assessment.get("source_url")
    source_url: Optional[str] = None
    if isinstance(raw_url, str):
        trimmed = raw_url.strip()
        ok, _ = is_valid_url(trimmed)
        if ok:
            source_url = trimmed

    src_name = (
        str(raw_assessment.get("source_name") or "").strip()
        or default_source_name
        or "Verified Recruitment Source"
    )
    notes = (
        str(raw_assessment.get("notes")).strip()
        if raw_assessment.get("notes") is not None and str(raw_assessment.get("notes")).strip()
        else None
    )

    return {
        "sections": sections,
        "last_verified": raw_last_verified or "Date unconfirmed",
        "last_verified_display": last_verified_display,
        "source_name": src_name,
        "source_url": source_url,
        "notes": notes,
    }


def load_company_assessment_lookup(companies_file: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """Load normalized `assessment` blocks keyed by lowercased company name from `data/companies.json`."""
    path = companies_file or (Path(__file__).resolve().parent.parent / "data" / "companies.json")
    lookup: Dict[str, Dict[str, Any]] = {}
    if not path.exists():
        return lookup
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            return lookup
        for comp_name, guide in data.items():
            if not isinstance(guide, dict) or "assessment" not in guide:
                continue
            normalized = normalize_assessment_pattern(
                guide.get("assessment"),
                default_source_name=guide.get("source_name"),
            )
            if normalized is not None:
                lookup[str(comp_name).strip().lower()] = normalized
    except Exception:
        return lookup
    return lookup
