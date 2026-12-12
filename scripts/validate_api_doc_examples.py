"""
API Documentation Example & Schema Alignment Validator.
=======================================================
Validates that OpenAPI specification examples (in `components.schemas`,
request bodies, and responses) and JSON examples in API documentation
align with the current schemas.

Usage:
    python scripts/validate_api_doc_examples.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def _resolve_ref(spec: Dict[str, Any], schema: Dict[str, Any]) -> Dict[str, Any]:
    ref = schema.get("$ref")
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return schema
    node: Any = spec
    for part in ref[2:].split("/"):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return schema
    return node if isinstance(node, dict) else schema


def _matches_type(value: Any, expected_type: str) -> bool:
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "null":
        return value is None
    return True


def validate_value_against_schema(
    spec: Dict[str, Any],
    value: Any,
    schema: Dict[str, Any],
    location: str,
) -> List[str]:
    """Recursively validates an example value against an OpenAPI/JSON Schema."""
    errors: List[str] = []
    resolved = _resolve_ref(spec, schema)

    if "enum" in resolved and value not in resolved["enum"]:
        errors.append(f"{location}: value {value!r} not in enum {resolved['enum']}")
        return errors

    expected_type = resolved.get("type")
    if isinstance(expected_type, str) and not _matches_type(value, expected_type):
        errors.append(f"{location}: expected type '{expected_type}', got {type(value).__name__}")
        return errors

    if isinstance(value, dict):
        required = resolved.get("required") or []
        for req_key in required:
            if req_key not in value:
                errors.append(f"{location}: missing required field '{req_key}'")
        props = resolved.get("properties") or {}
        for k, v in value.items():
            if k in props and isinstance(props[k], dict):
                errors.extend(validate_value_against_schema(spec, v, props[k], f"{location}.{k}"))
    elif isinstance(value, list) and isinstance(resolved.get("items"), dict):
        for idx, item in enumerate(value):
            errors.extend(validate_value_against_schema(spec, item, resolved["items"], f"{location}[{idx}]"))

    return errors


def validate_openapi_examples(spec: Dict[str, Any]) -> List[str]:
    """Validates all inline examples in OpenAPI schemas, requests, and responses."""
    errors: List[str] = []
    schemas = (spec.get("components") or {}).get("schemas") or {}
    for schema_name, schema_def in schemas.items():
        if isinstance(schema_def, dict) and "example" in schema_def:
            errors.extend(
                validate_value_against_schema(
                    spec,
                    schema_def["example"],
                    schema_def,
                    f"components.schemas.{schema_name}.example",
                )
            )

    paths = spec.get("paths") or {}
    for path_key, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, op in path_item.items():
            if not isinstance(op, dict):
                continue
            req_content = (op.get("requestBody") or {}).get("content") or {}
            for media_type, media_obj in req_content.items():
                if isinstance(media_obj, dict) and isinstance(media_obj.get("schema"), dict):
                    if "example" in media_obj:
                        errors.extend(
                            validate_value_against_schema(
                                spec,
                                media_obj["example"],
                                media_obj["schema"],
                                f"{method.upper()} {path_key} requestBody({media_type}).example",
                            )
                        )
            responses = op.get("responses") or {}
            for status_code, resp_obj in responses.items():
                resp_content = (resp_obj or {}).get("content") or {}
                for media_type, media_obj in resp_content.items():
                    if isinstance(media_obj, dict) and isinstance(media_obj.get("schema"), dict):
                        if "example" in media_obj:
                            errors.extend(
                                validate_value_against_schema(
                                    spec,
                                    media_obj["example"],
                                    media_obj["schema"],
                                    f"{method.upper()} {path_key} {status_code}({media_type}).example",
                                )
                            )
    return errors


def main() -> int:
    try:
        from routes import create_app

        app = create_app({"TESTING": True})
        client = app.test_client()
        resp = client.get("/api/v1/openapi.json")
        if resp.status_code != 200:
            print(f"[FAIL] Could not load /api/v1/openapi.json (HTTP {resp.status_code})")
            return 1
        spec = json.loads(resp.get_data(as_text=True))
    except Exception as exc:
        print(f"[FAIL] Error loading OpenAPI specification: {exc}")
        return 1

    errors = validate_openapi_examples(spec)
    if errors:
        print(f"[FAIL] Found {len(errors)} stale or invalid API documentation example(s):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("[PASS] All OpenAPI documentation examples align with current schemas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
