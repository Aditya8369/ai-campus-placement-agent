"""
Tests for City Cost-of-Living & Monthly Savings Estimator (#1949):
- Curated dataset covers major Indian cities with approximate rent/living costs and last-reviewed date
- Calculates approximate monthly savings from monthly in-hand salary and chosen city
- Missing city data raises a clear 404 message
- Adding a city to the JSON data file works with zero code changes
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class TestCityLivingCostsAndSavingsEstimator(unittest.TestCase):
    def test_dataset_has_major_indian_cities_approximate_notice_and_last_reviewed(self) -> None:
        from utils.city_living_costs import DATA_FILE_PATH, load_city_living_costs

        self.assertTrue(DATA_FILE_PATH.exists())
        catalog = load_city_living_costs()
        self.assertRegex(catalog["last_reviewed"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertIn("approximate", catalog["approximate_notice"].lower())

        city_ids = {c["id"] for c in catalog["cities"]}
        self.assertTrue({"bengaluru", "mumbai", "hyderabad", "pune", "delhi_ncr", "chennai"}.issubset(city_ids))

        for city in catalog["cities"]:
            self.assertTrue(city["is_approximate"])
            self.assertGreater(city["estimated_rent_inr"], 0)
            self.assertGreater(city["estimated_total_monthly_cost_inr"], city["estimated_rent_inr"])

    def test_estimate_monthly_savings_and_missing_city_handling(self) -> None:
        from utils.city_living_costs import (
            CityLivingCostError,
            compare_across_cities,
            estimate_monthly_savings,
        )

        est_blr = estimate_monthly_savings(70000, "bangalore")
        self.assertEqual(est_blr["city_id"], "bengaluru")
        self.assertEqual(est_blr["estimated_monthly_cost_inr"], 35000)
        self.assertEqual(est_blr["estimated_monthly_savings_inr"], 35000.0)
        self.assertFalse(est_blr["is_deficit"])
        self.assertTrue(est_blr["is_approximate"])
        self.assertIn("Approximate", est_blr["approximate_label"])

        est_mum = estimate_monthly_savings(35000, "Mumbai")
        self.assertEqual(est_mum["city_id"], "mumbai")
        self.assertEqual(est_mum["estimated_monthly_savings_inr"], -7000.0)
        self.assertTrue(est_mum["is_deficit"])

        # Missing city produces clear 404 error
        with self.assertRaises(CityLivingCostError) as ctx:
            estimate_monthly_savings(60000, "Atlantis")
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertTrue(ctx.exception.city_missing)
        self.assertIn("not currently available for 'Atlantis'", ctx.exception.message)
        self.assertIn("Bengaluru", ctx.exception.message)

        # Invalid salary produces 400 error
        with self.assertRaises(CityLivingCostError) as sal_ctx:
            estimate_monthly_savings(0, "bengaluru")
        self.assertEqual(sal_ctx.exception.status_code, 400)

        comparison = compare_across_cities(75000)
        self.assertGreaterEqual(len(comparison["comparisons"]), 8)

    def test_data_file_can_be_extended_without_code_changes(self) -> None:
        from utils.city_living_costs import DATA_FILE_PATH, estimate_monthly_savings

        with tempfile.TemporaryDirectory() as tmpdir:
            ext_path = Path(tmpdir) / "cities_extended.json"
            base = json.loads(DATA_FILE_PATH.read_text(encoding="utf-8"))
            base["cities"].append({
                "id": "jaipur",
                "name": "Jaipur",
                "state": "Rajasthan",
                "aliases": ["pink city"],
                "estimated_rent_inr": 10000,
                "food_and_groceries_inr": 5000,
                "commute_and_utilities_inr": 3000,
                "miscellaneous_inr": 2500,
                "notes": "Approximate shared flat near Sitapura/Malviya Nagar.",
            })
            ext_path.write_text(json.dumps(base), encoding="utf-8")

            est = estimate_monthly_savings(50000, "jaipur", data_path=ext_path)
            self.assertEqual(est["city_id"], "jaipur")
            self.assertEqual(est["estimated_monthly_cost_inr"], 20500)
            self.assertEqual(est["estimated_monthly_savings_inr"], 29500.0)


class TestCitySavingsUIAndWiring(unittest.TestCase):
    def test_template_js_and_blueprint_wiring(self) -> None:
        html = (REPO_ROOT / "templates" / "city_savings.html").read_text(encoding="utf-8")
        js = (REPO_ROOT / "static" / "js" / "city_savings.js").read_text(encoding="utf-8")
        bp = (REPO_ROOT / "blueprints" / "city_savings.py").read_text(encoding="utf-8")
        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        ctc_html = (REPO_ROOT / "templates" / "ctc_calculator.html").read_text(encoding="utf-8")

        self.assertIn("Approximate Estimates Only", html)
        self.assertIn("Last reviewed: {{ catalog.last_reviewed }}", html)
        self.assertIn('id="citySavingsSelect"', html)
        self.assertIn('id="monthlyInHandInput"', html)
        self.assertIn('id="citySavingsAlert"', html)

        self.assertIn("/api/city-savings/estimate", js)
        self.assertIn("citySavingsAlert", js)

        self.assertIn("/city-savings", bp)
        self.assertIn("/api/city-savings/cities", bp)
        self.assertIn("/api/city-savings/estimate", bp)
        self.assertIn("city_savings_bp", init_src)
        self.assertIn("/city-savings", index_html)
        self.assertIn("/city-savings", ctc_html)


if __name__ == "__main__":
    unittest.main()
