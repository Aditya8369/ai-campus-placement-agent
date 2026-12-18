"""Tests for utils.api_query_validator."""

import unittest

from utils.api_query_validator import (
    QueryValidationError,
    ValidatedListQuery,
    validate_list_query_params,
)


class TestAPIQueryValidator(unittest.TestCase):
    """Unit tests for validating API query parameters before DB queries."""

    def test_valid_parameters_return_bounded_query_and_safe_sql(self):
        validated = validate_list_query_params(
            {"page": "2", "per_page": "25", "sort_by": "created_at", "sort_dir": "asc", "stage": "Interview"},
            allowed_sort_fields=("created_at", "ats_score"),
            default_sort_by="created_at",
            allowed_filters=("stage", "company"),
        )
        self.assertIsInstance(validated, ValidatedListQuery)
        self.assertEqual(validated.page, 2)
        self.assertEqual(validated.per_page, 25)
        self.assertEqual(validated.offset, 25)
        self.assertEqual(validated.sort_by, "created_at")
        self.assertEqual(validated.sort_dir, "asc")
        self.assertEqual(validated.filters, {"stage": "Interview"})

        order_sql = validated.build_order_by_sql({"created_at": "a.created_at"})
        self.assertEqual(order_sql, "ORDER BY a.created_at ASC")

        where_sql, params = validated.build_where_sql({"stage": "a.stage"})
        self.assertEqual(where_sql, "WHERE a.stage = ?")
        self.assertEqual(params, ["Interview"])

    def test_defaults_applied_when_params_omitted(self):
        validated = validate_list_query_params(
            {},
            allowed_sort_fields=("created_at",),
            default_sort_by="created_at",
        )
        self.assertEqual(validated.page, 1)
        self.assertEqual(validated.per_page, 20)
        self.assertEqual(validated.offset, 0)
        self.assertEqual(validated.sort_dir, "desc")

    def test_negative_or_zero_or_huge_page_raises_validation_error(self):
        for bad_page in ("0", "-3", "999999", "abc"):
            with self.assertRaises(QueryValidationError) as ctx:
                validate_list_query_params(
                    {"page": bad_page},
                    allowed_sort_fields=("created_at",),
                    default_sort_by="created_at",
                )
            self.assertEqual(ctx.exception.field, "page")
            self.assertEqual(ctx.exception.http_status, 400)

    def test_per_page_exceeding_max_raises_out_of_bounds(self):
        with self.assertRaises(QueryValidationError) as ctx:
            validate_list_query_params(
                {"per_page": "500"},
                allowed_sort_fields=("created_at",),
                default_sort_by="created_at",
            )
        self.assertEqual(ctx.exception.code, "out_of_bounds")
        self.assertEqual(ctx.exception.field, "per_page")

    def test_unknown_sort_field_rejected(self):
        with self.assertRaises(QueryValidationError) as ctx:
            validate_list_query_params(
                {"sort_by": "password_hash; DROP TABLE users"},
                allowed_sort_fields=("created_at", "ats_score"),
                default_sort_by="created_at",
            )
        self.assertEqual(ctx.exception.code, "invalid_sort_field")

    def test_invalid_sort_direction_rejected(self):
        with self.assertRaises(QueryValidationError) as ctx:
            validate_list_query_params(
                {"sort_dir": "sideways"},
                allowed_sort_fields=("created_at",),
                default_sort_by="created_at",
            )
        self.assertEqual(ctx.exception.code, "invalid_sort_direction")

    def test_malformed_filter_value_rejected(self):
        with self.assertRaises(QueryValidationError) as ctx:
            validate_list_query_params(
                {"stage": "Applied'; DROP TABLE apps;--"},
                allowed_sort_fields=("created_at",),
                default_sort_by="created_at",
                allowed_filters=("stage",),
            )
        self.assertEqual(ctx.exception.code, "invalid_filter_value")
        self.assertFalse(ctx.exception.to_dict()["ok"])

    def test_empty_filters_produce_empty_where_clause(self):
        validated = validate_list_query_params(
            {"stage": "   "},
            allowed_sort_fields=("created_at",),
            default_sort_by="created_at",
            allowed_filters=("stage",),
        )
        where_sql, params = validated.build_where_sql({"stage": "a.stage"})
        self.assertEqual(where_sql, "")
        self.assertEqual(params, [])

    def test_build_limit_offset_sql_and_search_query_validation(self):
        from utils.api_query_validator import validate_search_query

        validated = validate_list_query_params(
            {"page": "3", "per_page": "15"},
            allowed_sort_fields=("created_at",),
            default_sort_by="created_at",
        )
        limit_sql, limit_params = validated.build_limit_offset_sql()
        self.assertEqual(limit_sql, "LIMIT ? OFFSET ?")
        self.assertEqual(limit_params, [15, 30])

        self.assertEqual(validate_search_query("  python   flask "), "python flask")
        with self.assertRaises(QueryValidationError) as ctx:
            validate_search_query("a" * 101)
        self.assertEqual(ctx.exception.code, "search_query_too_long")


if __name__ == "__main__":
    unittest.main()
