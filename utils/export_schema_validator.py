"""
JSON Export Schema Validator & Breaking-Change Guard (#2006).

Validates exported JSON payloads against the versioned JSON Schema files under
``data/schemas/`` and detects schema-breaking changes that require bumping
``schema_version`` and updating ``CHANGELOG.md``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SCHEMAS_DIR = Path(__file__).resolve().parents[1] / "data" / "schemas"


class ExportSchemaValidationError(ValueError):
    """Raised when an exported JSON payload fails schema validation."""


def _type_matches(value: Any, expected_type: str) -> bool:
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "null":
        return value is None
    return True


def _validate_node(value: Any, schema: Dict[str, Any], path: str, errors: List[str]) -> None:
    expected_type = schema.get("type")
    if isinstance(expected_type, str) and not _type_matches(value, expected_type):
        errors.append(f"{path}: expected type {expected_type!r}, got {type(value).__name__}")
        return

    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected constant {schema['const']!r}, got {value!r}")

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: expected one of {schema['enum']!r}, got {value!r}")

    if isinstance(value, str) and "pattern" in schema:
        if not re.search(schema["pattern"], value):
            errors.append(f"{path}: string {value!r} failed pattern {schema['pattern']!r}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")

    if isinstance(value, dict):
        props = schema.get("properties") or {}
        for req_key in schema.get("required") or []:
            if req_key not in value:
                errors.append(f"{path}: missing required key {req_key!r}")

        if schema.get("additionalProperties") is False:
            unknown = [k for k in value.keys() if k not in props]
            if unknown:
                errors.append(f"{path}: unexpected key(s) {unknown!r} disallowed by schema")

        for k, sub_schema in props.items():
            if k in value and isinstance(sub_schema, dict):
                _validate_node(value[k], sub_schema, f"{path}.{k}", errors)

    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        item_schema = schema["items"]
        for idx, item in enumerate(value):
            _validate_node(item, item_schema, f"{path}[{idx}]", errors)


def validate_export_against_schema(
    payload: Dict[str, Any],
    schema_path: Path,
) -> List[str]:
    """
    Validate a JSON export dictionary against a JSON Schema file.

    Returns an empty list on success; raises ``ExportSchemaValidationError`` if
    validation fails or ``jsonschema`` rejects the payload.
    """
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
    errors: List[str] = []

    try:
        import jsonschema  # type: ignore

        try:
            jsonschema.validate(instance=payload, schema=schema)
        except jsonschema.ValidationError as exc:
            errors.append(exc.message)
    except ImportError:
        pass

    _validate_node(payload, schema, "$", errors)
    if errors:
        raise ExportSchemaValidationError("; ".join(errors))
    return []


def detect_breaking_schema_changes(
    old_schema: Dict[str, Any],
    new_schema: Dict[str, Any],
    changelog_text: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compare two export schemas and flag breaking changes unless ``schema_version``
    was bumped and the new version is documented in ``CHANGELOG.md``.
    """
    reasons: List[str] = []

    old_props = old_schema.get("properties") or {}
    new_props = new_schema.get("properties") or {}
    old_req = set(old_schema.get("required") or [])
    new_req = set(new_schema.get("required") or [])

    removed_required = sorted(old_req - new_req)
    if removed_required:
        reasons.append(f"Removed required field(s): {removed_required}")

    added_required = sorted(new_req - old_req)
    if added_required:
        reasons.append(f"Added new required field(s): {added_required}")

    for prop_name, old_def in old_props.items():
        if prop_name not in new_props:
            reasons.append(f"Removed property: {prop_name!r}")
        else:
            old_t = old_def.get("type")
            new_t = new_props[prop_name].get("type")
            if old_t != new_t:
                reasons.append(f"Changed type of {prop_name!r} from {old_t!r} to {new_t!r}")

    old_ver = str((old_props.get("schema_version") or {}).get("const") or "")
    new_ver = str((new_props.get("schema_version") or {}).get("const") or "")
    version_bumped = bool(old_ver and new_ver and new_ver != old_ver)

    changelog_updated = True
    if changelog_text is not None and new_ver:
        changelog_updated = new_ver in changelog_text

    is_breaking = bool(reasons)
    policy_compliant = (not is_breaking) or (version_bumped and changelog_updated)

    return {
        "is_breaking": is_breaking,
        "reasons": reasons,
        "old_version": old_ver,
        "new_version": new_ver,
        "version_bumped": version_bumped,
        "changelog_updated": changelog_updated,
        "policy_compliant": policy_compliant,
    }
