import csv
import io
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

SUPPORTED_BRANCHES: Dict[str, str] = {
    "CSE": "Computer Science & Engineering (CSE)",
    "IT": "Information Technology (IT)",
    "AI_DS": "Artificial Intelligence & Data Science (AI & DS)",
    "ECE": "Electronics & Telecommunication (ECE / ENTC)",
    "EEE": "Electrical & Electronics Engineering (EEE)",
    "MECH": "Mechanical Engineering (MECH)",
    "CIVIL": "Civil Engineering (CIVIL)",
}

BORDERLINE_CGPA_WINDOW = 0.3


class EligibilityValidationError(Exception):
    """Raised when candidate academic inputs or export options are invalid."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _load_json_file(path: str, fallback: Any) -> Any:
    if not path or not os.path.exists(path):
        return fallback
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return fallback


def load_company_eligibility_catalog(
    companies_path: Optional[str] = None,
    rules_path: Optional[str] = None,
) -> tuple[List[Dict[str, Any]], float]:
    """
    Merges recruiter metadata from `data/companies.json` with eligibility thresholds
    from `data/eligibility_rules.json`. Works gracefully even if `companies.json`
    is a dict or a list, or contains extra companies.
    """
    c_path = companies_path or os.path.join("data", "companies.json")
    r_path = rules_path or os.path.join("data", "eligibility_rules.json")

    raw_companies = _load_json_file(c_path, {})
    raw_rules_doc = _load_json_file(r_path, {})

    margin = float(raw_rules_doc.get("borderline_cgpa_margin", BORDERLINE_CGPA_WINDOW))
    default_rule = raw_rules_doc.get(
        "default_rule",
        {
            "min_cgpa": 6.5,
            "min_tenth_pct": 60.0,
            "min_twelfth_pct": 60.0,
            "max_active_backlogs": 0,
            "allowed_branches": list(SUPPORTED_BRANCHES.keys()),
            "role_track": "Software Development Engineer",
        },
    )
    company_rules_map: Dict[str, Dict[str, Any]] = raw_rules_doc.get("companies") or {}

    company_profiles: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw_companies, dict):
        # Support either {"companies": [...]} or {"Google": {...}, ...}
        if isinstance(raw_companies.get("companies"), list):
            for entry in raw_companies["companies"]:
                if isinstance(entry, dict) and entry.get("name"):
                    company_profiles[str(entry["name"]).strip()] = entry
        else:
            for name, meta in raw_companies.items():
                if isinstance(meta, dict):
                    company_profiles[str(name).strip()] = meta
    elif isinstance(raw_companies, list):
        for entry in raw_companies:
            if isinstance(entry, dict) and entry.get("name"):
                company_profiles[str(entry["name"]).strip()] = entry

    all_names = list(dict.fromkeys(list(company_rules_map.keys()) + list(company_profiles.keys())))
    merged: List[Dict[str, Any]] = []

    for name in all_names:
        rule = {**default_rule, **(company_rules_map.get(name) or {})}
        profile = company_profiles.get(name) or {}
        merged.append(
            {
                "company": name,
                "role_track": rule.get("role_track")
                or profile.get("role")
                or "Software Development Engineer",
                "min_cgpa": float(rule.get("min_cgpa", 6.5)),
                "min_tenth_pct": float(rule.get("min_tenth_pct", 60.0)),
                "min_twelfth_pct": float(rule.get("min_twelfth_pct", 60.0)),
                "max_active_backlogs": int(rule.get("max_active_backlogs", 0)),
                "allowed_branches": [
                    str(b).strip().upper()
                    for b in (rule.get("allowed_branches") or SUPPORTED_BRANCHES.keys())
                ],
                "hiring_focus": profile.get("focus") or profile.get("overview") or "",
            }
        )

    return merged, margin


def validate_student_academics(raw_input: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(raw_input, dict):
        raise EligibilityValidationError("Invalid academic profile payload.")

    grade_scale = raw_input.get("grade_scale")
    cgpa_multiplier = raw_input.get("cgpa_multiplier", raw_input.get("multiplier"))
    raw_grade = raw_input.get("grade_value") if raw_input.get("grade_value") is not None else raw_input.get("cgpa")

    if grade_scale and str(grade_scale).strip().lower() not in ("cgpa", "cgpa_10", "10", "10-point"):
        from utils.grade_converter_service import GradeConversionError, convert_grade

        try:
            conv = convert_grade(raw_grade, from_scale=str(grade_scale), multiplier=cgpa_multiplier)
            cgpa = float(conv["converted"]["cgpa_10"])
        except GradeConversionError as exc:
            raise EligibilityValidationError(str(exc)) from exc
    else:
        try:
            cgpa = float(raw_grade)
        except (TypeError, ValueError) as exc:
            raise EligibilityValidationError("Current CGPA must be a valid number between 0.0 and 10.0.") from exc

        if not (0.0 <= cgpa <= 10.0):
            raise EligibilityValidationError("Current CGPA must be between 0.0 and 10.0.")

    try:
        tenth_pct = float(raw_input.get("tenth_pct"))
        twelfth_pct = float(raw_input.get("twelfth_pct"))
    except (TypeError, ValueError) as exc:
        raise EligibilityValidationError("10th and 12th percentages must be valid numbers between 0 and 100.") from exc

    if not (0.0 <= tenth_pct <= 100.0) or not (0.0 <= twelfth_pct <= 100.0):
        raise EligibilityValidationError("10th and 12th percentages must be between 0 and 100.")

    try:
        backlogs = int(raw_input.get("backlogs", 0))
    except (TypeError, ValueError) as exc:
        raise EligibilityValidationError("Active backlogs count must be a non-negative integer.") from exc

    if backlogs < 0:
        raise EligibilityValidationError("Active backlogs count cannot be negative.")

    raw_branch = str(raw_input.get("branch") or "").strip()
    branch = raw_branch.upper()
    if branch not in SUPPORTED_BRANCHES and raw_branch:
        try:
            from utils.vocabulary_service import get_branch_code
            mapped_code = get_branch_code(raw_branch)
            if mapped_code and mapped_code in SUPPORTED_BRANCHES:
                branch = mapped_code
        except Exception:
            pass
    if branch not in SUPPORTED_BRANCHES:
        raise EligibilityValidationError(
            f"Unsupported branch '{branch}'. Choose from: {', '.join(SUPPORTED_BRANCHES.keys())}."
        )

    return {
        "cgpa": round(cgpa, 2),
        "tenth_pct": round(tenth_pct, 2),
        "twelfth_pct": round(twelfth_pct, 2),
        "backlogs": backlogs,
        "branch": branch,
        "branch_label": SUPPORTED_BRANCHES[branch],
    }


def evaluate_company_eligibility(
    raw_input: Dict[str, Any],
    companies_path: Optional[str] = None,
    rules_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Evaluates a student's academic metrics against all campus recruiters and classifies
    each company into:
      - `eligible`: Meets CGPA, 10th %, 12th %, active backlogs, and branch rules.
      - `borderline`: Meets 10th %, 12th %, backlogs, and branch rules, and CGPA is
                      within 0.3 points below the cutoff (`min_cgpa - 0.3 <= cgpa < min_cgpa`).
      - `ineligible`: Fails one or more hard criteria (lists every exact reason).
    """
    profile = validate_student_academics(raw_input)
    catalog, margin = load_company_eligibility_catalog(
        companies_path=companies_path,
        rules_path=rules_path,
    )

    eligible_list: List[Dict[str, Any]] = []
    borderline_list: List[Dict[str, Any]] = []
    ineligible_list: List[Dict[str, Any]] = []
    all_results: List[Dict[str, Any]] = []

    for rule in catalog:
        hard_reasons: List[str] = []

        if profile["branch"] not in rule["allowed_branches"]:
            hard_reasons.append(
                f"Branch {profile['branch']} not eligible (Allowed: {', '.join(rule['allowed_branches'])})"
            )

        if profile["backlogs"] > rule["max_active_backlogs"]:
            hard_reasons.append(
                f"Active backlogs ({profile['backlogs']}) exceed maximum allowed ({rule['max_active_backlogs']})"
            )

        if profile["tenth_pct"] < rule["min_tenth_pct"]:
            hard_reasons.append(
                f"10th percentage ({profile['tenth_pct']:.1f}%) below required {rule['min_tenth_pct']:.1f}%"
            )

        if profile["twelfth_pct"] < rule["min_twelfth_pct"]:
            hard_reasons.append(
                f"12th percentage ({profile['twelfth_pct']:.1f}%) below required {rule['min_twelfth_pct']:.1f}%"
            )

        cgpa_gap = round(rule["min_cgpa"] - profile["cgpa"], 2)
        is_cgpa_met = profile["cgpa"] >= rule["min_cgpa"]
        is_cgpa_borderline = (not is_cgpa_met) and (0.0 < cgpa_gap <= round(margin + 1e-9, 2))

        if hard_reasons:
            if not is_cgpa_met:
                hard_reasons.append(
                    f"CGPA ({profile['cgpa']:.2f}) below cutoff {rule['min_cgpa']:.2f} (short by {cgpa_gap:.2f})"
                )
            status = "ineligible"
            status_label = "Ineligible"
            reasons = hard_reasons
        elif is_cgpa_met:
            status = "eligible"
            status_label = "Eligible"
            reasons = ["Meets all academic, backlog, and branch criteria."]
        elif is_cgpa_borderline:
            status = "borderline"
            status_label = "Borderline"
            reasons = [
                f"CGPA ({profile['cgpa']:.2f}) is within {margin:.1f} of cutoff {rule['min_cgpa']:.2f} "
                f"(short by {cgpa_gap:.2f}); eligible if cutoff relaxes or after next semester."
            ]
        else:
            status = "ineligible"
            status_label = "Ineligible"
            reasons = [
                f"CGPA ({profile['cgpa']:.2f}) below cutoff {rule['min_cgpa']:.2f} (short by {cgpa_gap:.2f})"
            ]

        entry = {
            "company": rule["company"],
            "role_track": rule["role_track"],
            "status": status,
            "status_label": status_label,
            "reasons": reasons,
            "reason_summary": "; ".join(reasons),
            "criteria": {
                "min_cgpa": rule["min_cgpa"],
                "min_tenth_pct": rule["min_tenth_pct"],
                "min_twelfth_pct": rule["min_twelfth_pct"],
                "max_active_backlogs": rule["max_active_backlogs"],
                "allowed_branches": rule["allowed_branches"],
            },
            "cgpa_gap": max(0.0, cgpa_gap),
        }

        all_results.append(entry)
        if status == "eligible":
            eligible_list.append(entry)
        elif status == "borderline":
            borderline_list.append(entry)
        else:
            ineligible_list.append(entry)

    return {
        "student_profile": profile,
        "borderline_margin": margin,
        "counts": {
            "total": len(all_results),
            "eligible": len(eligible_list),
            "borderline": len(borderline_list),
            "ineligible": len(ineligible_list),
        },
        "eligible": eligible_list,
        "borderline": borderline_list,
        "ineligible": ineligible_list,
        "results": all_results,
    }


def export_filtered_shortlist(
    evaluation: Dict[str, Any],
    status_filter: str = "all",
    export_format: str = "json",
) -> tuple[str, str, str]:
    """
    Filters evaluated company results by `status_filter` ('all', 'eligible',
    'borderline', 'ineligible', or 'eligible_and_borderline') and serializes
    to CSV or JSON.

    Returns:
        (serialized_content, mimetype, download_filename)
    """
    clean_filter = (status_filter or "all").strip().lower()
    valid_filters = {"all", "eligible", "borderline", "ineligible", "eligible_and_borderline"}
    if clean_filter not in valid_filters:
        raise EligibilityValidationError(
            f"Unsupported filter '{status_filter}'. Valid options: {', '.join(sorted(valid_filters))}."
        )

    clean_fmt = (export_format or "json").strip().lower()
    if clean_fmt not in ("json", "csv"):
        raise EligibilityValidationError("Export format must be either 'csv' or 'json'.")

    all_rows: List[Dict[str, Any]] = evaluation.get("results") or []
    if clean_filter == "all":
        filtered = all_rows
    elif clean_filter == "eligible_and_borderline":
        filtered = [r for r in all_rows if r["status"] in ("eligible", "borderline")]
    else:
        filtered = [r for r in all_rows if r["status"] == clean_filter]

    if clean_fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "Company",
                "Role Track",
                "Eligibility Status",
                "Min CGPA",
                "Min 10th %",
                "Min 12th %",
                "Max Backlogs",
                "Allowed Branches",
                "Details / Reason",
            ]
        )
        for item in filtered:
            crit = item["criteria"]
            writer.writerow(
                [
                    item["company"],
                    item["role_track"],
                    item["status_label"],
                    f"{crit['min_cgpa']:.2f}",
                    f"{crit['min_tenth_pct']:.1f}",
                    f"{crit['min_twelfth_pct']:.1f}",
                    crit["max_active_backlogs"],
                    ", ".join(crit["allowed_branches"]),
                    item["reason_summary"],
                ]
            )
        return (
            buf.getvalue(),
            "text/csv; charset=utf-8",
            f"eligibility_shortlist_{clean_filter}.csv",
        )

    payload = {
        "schema": "campus-eligibility-shortlist-v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "filter": clean_filter,
        "student_profile": evaluation.get("student_profile", {}),
        "count": len(filtered),
        "shortlist": filtered,
    }
    return (
        json.dumps(payload, indent=2, ensure_ascii=False),
        "application/json; charset=utf-8",
        f"eligibility_shortlist_{clean_filter}.json",
    )
