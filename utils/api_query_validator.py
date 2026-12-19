"""Shared API query parameter validation before executing database queries.

Validates pagination (`page`, `per_page`/`limit`), sorting (`sort_by`,
`sort_dir`), and allowed filter parameters against documented bounds and
whitelists, returning consistent client errors and safe parameterized SQL
fragments.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from utils.sql_safety import require_valid_identifier


DEFAULT_PAGE = 1
DEFAULT_PER_PAGE = 20
MAX_PAGE = 10_000
MAX_PER_PAGE = 100
VALID_SORT_DIRECTIONS = ("asc", "desc")
SAFE_FILTER_VALUE_REGEX = re.compile(r"^[A-Za-z0-9 _.\-@/+]{1,100}$")


@dataclass(frozen=True)
class QueryValidationError(ValueError):
    """Structured client error raised when API query parameters are invalid."""

    field: str
    code: str
    message: str
    http_status: int = 400

    def to_dict(self) -> Dict[str, Any]:
        """Serialize error for consistent API JSON responses."""
        return {
            "ok": False,
            "error": {
                "code": self.code,
                "field": self.field,
                "message": self.message,
                "status": self.http_status,
            },
        }


@dataclass(frozen=True)
class ValidatedListQuery:
    """Validated, bounded, and safe-to-execute list query parameters."""

    page: int
    per_page: int
    offset: int
    sort_by: str
    sort_dir: str
    filters: Dict[str, str] = field(default_factory=dict)

    def build_order_by_sql(self, column_map: Mapping[str, str]) -> str:
        """Return a safe ORDER BY clause using a whitelisted column mapping."""
        column = column_map.get(self.sort_by)
        if not column:
            raise ValueError(f"Unmapped sort field: {self.sort_by}")
        safe_col = require_valid_identifier(column, kind="column")
        direction = "ASC" if self.sort_dir == "asc" else "DESC"
        return "ORDER BY " + safe_col + " " + direction

    def build_where_sql(
        self,
        column_map: Mapping[str, str],
    ) -> Tuple[str, List[Any]]:
        """Build a parameterized WHERE clause and bind-parameter list."""
        clauses: List[str] = []
        params: List[Any] = []
        for key, value in self.filters.items():
            column = column_map.get(key)
            if not column:
                continue
            safe_col = require_valid_identifier(column, kind="column")
            clauses.append(safe_col + " = ?")
            params.append(value)
        if not clauses:
            return "", []
        return "WHERE " + " AND ".join(clauses), params

    def to_dict(self) -> Dict[str, Any]:
        """Serialize validated query parameters."""
        return {
            "page": self.page,
            "per_page": self.per_page,
            "offset": self.offset,
            "sort_by": self.sort_by,
            "sort_dir": self.sort_dir,
            "filters": dict(self.filters),
        }

    def build_limit_offset_sql(self) -> Tuple[str, List[int]]:
        """Return a parameterized LIMIT/OFFSET SQL clause and bind parameters."""
        return "LIMIT ? OFFSET ?", [self.per_page, self.offset]


def validate_search_query(raw_query: Any, max_length: int = 100) -> str:
    """Validate and sanitize an optional free-text search query parameter."""
    if raw_query is None:
        return ""
    cleaned = " ".join(str(raw_query).split())
    if len(cleaned) > max_length:
        raise QueryValidationError(
            field="q",
            code="search_query_too_long",
            message=f"Search query must not exceed {max_length} characters.",
        )
    return cleaned


def _parse_bounded_int(
    raw_value: Any,
    field_name: str,
    default: int,
    min_val: int,
    max_val: int,
) -> int:
    """Parse an integer query parameter and enforce [min_val, max_val] bounds."""
    if raw_value is None or str(raw_value).strip() == "":
        return default
    raw_str = str(raw_value).strip()
    if not re.fullmatch(r"-?\d+", raw_str):
        raise QueryValidationError(
            field=field_name,
            code="invalid_integer",
            message=f"Parameter '{field_name}' must be an integer.",
        )
    value = int(raw_str)
    if value < min_val or value > max_val:
        raise QueryValidationError(
            field=field_name,
            code="out_of_bounds",
            message=f"Parameter '{field_name}' must be between {min_val} and {max_val}.",
        )
    return value


def validate_list_query_params(
    query_params: Mapping[str, Any],
    allowed_sort_fields: Sequence[str],
    default_sort_by: str,
    default_sort_dir: str = "desc",
    allowed_filters: Optional[Iterable[str]] = None,
    max_page: int = MAX_PAGE,
    max_per_page: int = MAX_PER_PAGE,
) -> ValidatedListQuery:
    """Validate pagination, sorting, and filter query parameters before DB execution."""
    params = query_params or {}

    page = _parse_bounded_int(
        params.get("page"),
        field_name="page",
        default=DEFAULT_PAGE,
        min_val=1,
        max_val=max_page,
    )
    raw_per_page = params.get("per_page", params.get("limit"))
    per_page = _parse_bounded_int(
        raw_per_page,
        field_name="per_page",
        default=DEFAULT_PER_PAGE,
        min_val=1,
        max_val=max_per_page,
    )

    sort_by_raw = params.get("sort_by")
    sort_by = str(sort_by_raw).strip() if sort_by_raw is not None and str(sort_by_raw).strip() else default_sort_by
    if sort_by not in allowed_sort_fields:
        allowed_str = ", ".join(allowed_sort_fields)
        raise QueryValidationError(
            field="sort_by",
            code="invalid_sort_field",
            message=f"Unsupported sort_by '{sort_by}'. Allowed values: {allowed_str}.",
        )

    sort_dir_raw = params.get("sort_dir")
    sort_dir = (
        str(sort_dir_raw).strip().lower()
        if sort_dir_raw is not None and str(sort_dir_raw).strip()
        else default_sort_dir.lower()
    )
    if sort_dir not in VALID_SORT_DIRECTIONS:
        raise QueryValidationError(
            field="sort_dir",
            code="invalid_sort_direction",
            message="Parameter 'sort_dir' must be 'asc' or 'desc'.",
        )

    allowed_filter_set = set(allowed_filters or ())
    validated_filters: Dict[str, str] = {}
    for filter_key in sorted(allowed_filter_set):
        if filter_key not in params:
            continue
        raw_val = params.get(filter_key)
        if raw_val is None or str(raw_val).strip() == "":
            continue
        cleaned_val = str(raw_val).strip()
        if not SAFE_FILTER_VALUE_REGEX.fullmatch(cleaned_val):
            raise QueryValidationError(
                field=filter_key,
                code="invalid_filter_value",
                message=f"Filter '{filter_key}' contains unsupported characters or exceeds length limit.",
            )
        validated_filters[filter_key] = cleaned_val

    offset = (page - 1) * per_page
    return ValidatedListQuery(
        page=page,
        per_page=per_page,
        offset=offset,
        sort_by=sort_by,
        sort_dir=sort_dir,
        filters=validated_filters,
    )
