"""Tests for utils.jd_section_trimmer."""

import unittest

from utils.jd_section_trimmer import (
    build_cleaned_jd_from_selection,
    split_jd_for_review,
)


class TestJDSectionTrimmer(unittest.TestCase):
    """Unit tests for removing irrelevant JD sections before matching."""

    def test_flags_boilerplate_and_keeps_only_selected_sections(self):
        jd = (
            "Required Skills: Python, SQL, Flask.\n\n"
            "Benefits & Perks: Free lunch and gym membership.\n\n"
            "Equal Opportunity Employer: We celebrate diversity."
        )
        sections = split_jd_for_review(jd)
        self.assertEqual(len(sections), 3)
        self.assertFalse(sections[0].is_likely_boilerplate)
        self.assertTrue(sections[1].is_likely_boilerplate)
        self.assertTrue(sections[2].is_likely_boilerplate)

        cleaned = build_cleaned_jd_from_selection(sections, excluded_indices=[1, 2])
        self.assertEqual(cleaned, "Required Skills: Python, SQL, Flask.")


if __name__ == "__main__":
    unittest.main()
