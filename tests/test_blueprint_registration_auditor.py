"""Tests for utils.blueprint_registration_auditor."""

import unittest

from utils.blueprint_registration_auditor import audit_blueprint_registration


class TestBlueprintRegistrationAuditor(unittest.TestCase):
    """Unit tests for auditing standalone blueprints."""

    def test_separates_registered_from_unregistered_blueprints(self):
        res = audit_blueprint_registration(
            ["big_o_workbench", "cidr_calculator", "orphan_bp"],
            ["big_o_workbench", "cidr_calculator"],
        )
        self.assertEqual(res["registered"], ["big_o_workbench", "cidr_calculator"])
        self.assertEqual(res["unregistered"], ["orphan_bp"])


if __name__ == "__main__":
    unittest.main()
