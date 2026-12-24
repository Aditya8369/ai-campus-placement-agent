"""Schema validation tests for data/company_eligibility_criteria.json (#2594)."""

import json
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "company_eligibility_criteria.json"
REQUIRED_KEYS = {
    "name",
    "role",
    "min_tenth_pct",
    "min_twelfth_pct",
    "min_degree_pct",
    "max_active_backlogs",
    "backlog_policy",
    "allowed_branches",
    "last_updated",
}


def test_company_eligibility_criteria_schema():
    assert DATA_PATH.exists(), "data/company_eligibility_criteria.json must exist"
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    assert "companies" in data and isinstance(data["companies"], list)
    assert len(data["companies"]) > 0

    seen_names = set()
    for entry in data["companies"]:
        missing = REQUIRED_KEYS - set(entry.keys())
        assert not missing, f"Entry {entry.get('name')} missing keys: {sorted(missing)}"
        name = entry["name"].strip()
        assert name, "Company name must be non-empty"
        assert name.lower() not in seen_names, f"Duplicate company name: {name}"
        seen_names.add(name.lower())
        assert isinstance(entry["allowed_branches"], list) and len(entry["allowed_branches"]) > 0
