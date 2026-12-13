import os
import tempfile
import unittest

from utils.resume_diff_engine import (
    ResumeDiffError,
    compare_resume_versions,
    compute_section_scores,
    count_resume_versions,
    delete_resume_version,
    list_resume_versions,
    rename_resume_version,
    save_resume_version,
)


class ResumeVersionsIssue1804Tests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_versions_1804.db")

    def tearDown(self):
        self.tmpdir.cleanup()

    def _sample_payload(self, label: str, text: str, company: str = "Acme", score=None):
        payload = {
            "version_label": label,
            "target_company": company,
            "target_role": "Backend Engineer",
            "resume_text": text,
        }
        if score is not None:
            payload["ats_score"] = score
        return payload

    def test_account_version_limit_enforced_and_freed_on_delete(self):
        alice = "student-alice"
        bob = "student-bob"
        base_text = (
            "Summary\nBackend engineer specializing in APIs.\n"
            "Skills\nPython, SQL, Docker\n"
            "Experience\nBuilt scalable REST services handling 5000 requests.\n"
            "Education\nB.Tech Computer Science, CGPA 8.7\n"
        )

        saved_ids = []
        for idx in range(1, 4):
            item = save_resume_version(
                alice,
                self._sample_payload(f"v{idx} - Tailored {idx}", base_text),
                db_path=self.db_path,
                max_versions=3,
            )
            saved_ids.append(item["id"])

        self.assertEqual(count_resume_versions(alice, db_path=self.db_path), 3)

        # Exceeding per-account limit must raise ResumeDiffError
        with self.assertRaises(ResumeDiffError) as ctx:
            save_resume_version(
                alice,
                self._sample_payload("v4 - Over Limit", base_text),
                db_path=self.db_path,
                max_versions=3,
            )
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("limit", ctx.exception.message.lower())

        # Independent account still has its own quota
        bob_item = save_resume_version(
            bob,
            self._sample_payload("Bob v1", base_text),
            db_path=self.db_path,
            max_versions=3,
        )
        self.assertEqual(count_resume_versions(bob, db_path=self.db_path), 1)
        self.assertEqual(bob_item["user_id"], bob)

        # Deleting one frees a slot for Alice
        self.assertTrue(delete_resume_version(alice, saved_ids[0], db_path=self.db_path))
        self.assertEqual(count_resume_versions(alice, db_path=self.db_path), 2)
        v4 = save_resume_version(
            alice,
            self._sample_payload("v4 - Replaced Slot", base_text),
            db_path=self.db_path,
            max_versions=3,
        )
        self.assertEqual(v4["version_label"], "v4 - Replaced Slot")

    def test_rename_and_delete_enforced_for_owner_only(self):
        owner = "student-owner"
        intruder = "student-intruder"
        resume_text = (
            "Skills\nPython, FastAPI, PostgreSQL, Redis, Git\n"
            "Experience\nEngineered distributed backend workers reducing latency by 35%.\n"
        )
        version = save_resume_version(
            owner,
            self._sample_payload("Google Draft 1", resume_text, company="Google"),
            db_path=self.db_path,
        )

        # Non-owner cannot rename
        with self.assertRaises(ResumeDiffError) as rename_ctx:
            rename_resume_version(intruder, version["id"], "Tampered Name", db_path=self.db_path)
        self.assertEqual(rename_ctx.exception.status_code, 403)

        # Non-owner cannot delete
        with self.assertRaises(ResumeDiffError) as del_ctx:
            delete_resume_version(intruder, version["id"], db_path=self.db_path)
        self.assertEqual(del_ctx.exception.status_code, 403)

        # Non-owner cannot compare another student's version
        intruder_v = save_resume_version(
            intruder,
            self._sample_payload("Intruder Draft", resume_text),
            db_path=self.db_path,
        )
        with self.assertRaises(ResumeDiffError) as cmp_ctx:
            compare_resume_versions(intruder, version["id"], intruder_v["id"], db_path=self.db_path)
        self.assertEqual(cmp_ctx.exception.status_code, 403)

        # Owner can rename cleanly
        renamed = rename_resume_version(owner, version["id"], "Google SWE Tailored", db_path=self.db_path)
        self.assertEqual(renamed["version_label"], "Google SWE Tailored")
        versions_for_owner = list_resume_versions(owner, db_path=self.db_path)
        self.assertEqual(versions_for_owner[0]["version_label"], "Google SWE Tailored")

        # Blank rename rejected
        with self.assertRaises(ResumeDiffError) as blank_ctx:
            rename_resume_version(owner, version["id"], "   ", db_path=self.db_path)
        self.assertEqual(blank_ctx.exception.status_code, 400)

        # Owner can delete cleanly; missing ID returns False
        self.assertTrue(delete_resume_version(owner, version["id"], db_path=self.db_path))
        self.assertFalse(delete_resume_version(owner, version["id"], db_path=self.db_path))

    def test_compare_two_versions_by_section_scores_and_detected_keywords(self):
        student = "student-compare"
        v1_text = (
            "Skills\nPython, SQL\n"
            "Projects\nBuilt a web tool with Flask.\n"
        )
        v2_text = (
            "Summary\nComputer Science undergraduate focused on cloud backend systems using Python and Docker.\n"
            "Skills\nPython, SQL, FastAPI, Docker, Kubernetes, PostgreSQL, Redis, CI/CD\n"
            "Experience\nEngineered API gateway services handling 5000 requests and reduced p95 latency by 45%.\n"
            "Projects\nDesigned microservices pipeline with Kubernetes and Redis caching.\n"
            "Education\nB.Tech Computer Science Engineering, XYZ University, CGPA 8.9, 2026\n"
        )

        v1 = save_resume_version(
            student,
            self._sample_payload("v1 - Basic Draft", v1_text, company="Stripe", score=61.0),
            db_path=self.db_path,
        )
        v2 = save_resume_version(
            student,
            self._sample_payload("v2 - Stripe Tailored", v2_text, company="Stripe", score=89.5),
            db_path=self.db_path,
        )

        comp = compare_resume_versions(student, v1["id"], v2["id"], db_path=self.db_path)
        metrics = comp["metrics"]

        # Overall winner comparison
        self.assertEqual(metrics["score_delta"], 28.5)
        self.assertEqual(metrics["winner"], "target")
        self.assertEqual(metrics["higher_scoring_version_id"], v2["id"])
        self.assertEqual(metrics["higher_scoring_version_label"], "v2 - Stripe Tailored")

        # Detected keywords comparison
        self.assertEqual(set(metrics["shared_keywords"]), {"python", "sql"})
        self.assertIn("flask", metrics["lost_keywords"])
        self.assertTrue({"docker", "fastapi", "kubernetes", "postgresql", "redis"}.issubset(set(metrics["gained_keywords"])))
        self.assertIn("python", comp["base_version"]["detected_keywords"])
        self.assertIn("kubernetes", comp["target_version"]["detected_keywords"])

        # Section scores comparison
        section_map = {item["section"]: item for item in comp["section_comparison"]}
        self.assertEqual(section_map["summary"]["base_score"], 0.0)
        self.assertGreater(section_map["summary"]["target_score"], 0.0)
        self.assertEqual(section_map["summary"]["better"], "target")
        self.assertGreater(section_map["skills"]["delta"], 0.0)
        self.assertGreater(section_map["experience"]["target_score"], section_map["experience"]["base_score"])
        self.assertGreater(section_map["education"]["target_score"], 0.0)
        self.assertEqual(metrics["section_score_deltas"]["education"], section_map["education"]["delta"])

        # Direct unit check of compute_section_scores empty input guard
        empty_scores = compute_section_scores("")
        self.assertTrue(all(score == 0.0 for score in empty_scores.values()))

    def test_template_and_js_contain_version_limit_rename_delete_and_section_scores(self):
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root_dir, "templates", "resume_diff.html"), "r", encoding="utf-8") as fh:
            html = fh.read()
        with open(os.path.join(root_dir, "static", "js", "resume_diff.js"), "r", encoding="utf-8") as fh:
            js = fh.read()

        for marker in (
            "versionLimitBadge",
            "savedVersionsList",
            "btn-rename-version",
            "btn-delete-version",
            "betterVersionBanner",
            "sectionScoresComparisonTable",
            "sectionScoresTableBody",
            "lostAndSharedKeywordsBar",
        ):
            self.assertIn(marker, html)

        for js_marker in (
            "sectionScoresTableBody",
            "betterVersionBanner",
            "btn-rename-version",
            "btn-delete-version",
            "PATCH",
            "DELETE",
        ):
            self.assertIn(js_marker, js)


if __name__ == "__main__":
    unittest.main()
