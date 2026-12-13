from pathlib import Path
import unittest

from utils.resume_language_detector import ResumeLanguageDetector


REPO_ROOT = Path(__file__).resolve().parent.parent


class ResumeLanguagePreflightTests(unittest.TestCase):
    def setUp(self):
        self.detector = ResumeLanguageDetector()

    def test_normal_english_resume_never_shows_warning(self):
        english_resume = """
        Software Engineer Resume
        Summary: Computer science graduate with experience developing full-stack web applications.
        Education: Bachelor of Technology in Computer Science, State University.
        Skills: Python, JavaScript, SQL, Git, Docker, Flask, Data Structures, Algorithms.
        Experience: Developed REST APIs and managed PostgreSQL database integration.
        Projects: Placement preparation portal with AI evaluation modules.
        Certifications: AWS Certified Cloud Practitioner.
        """
        result = self.detector.detect_language(english_resume)
        self.assertEqual(result["detected_code"], "en")
        self.assertTrue(result["is_supported"])
        self.assertFalse(result["requires_warning"])
        self.assertFalse(result["is_garbled"])
        self.assertFalse(result["is_mixed"])

    def test_other_language_triggers_warning(self):
        spanish_resume = """
        Currículum Vitae
        Experiencia: Desarrollador de software con experiencia en proyectos de ingeniería.
        Educación: Licenciatura en Ciencias de la Computación, Universidad Nacional.
        Habilidades: Python, desarrollo web, bases de datos relacionales y análisis de datos.
        Responsabilidades: Diseñado e implementado servicios backend para la plataforma educativa.
        """
        result = self.detector.detect_language(spanish_resume)
        self.assertEqual(result["detected_code"], "es")
        self.assertFalse(result["is_supported"])
        self.assertTrue(result["requires_warning"])
        self.assertFalse(result["is_garbled"])

    def test_mixed_language_triggers_warning(self):
        mixed_resume = """
        Software Engineer Resume
        Summary: Experienced developer in backend systems, projects, and education.
        Experiencia: Desarrollador de software en proyectos de ingeniería y universidad.
        Habilidades: Educación, responsabilidades, sistemas, conocimientos, tecnología.
        """
        result = self.detector.detect_language(mixed_resume)
        self.assertEqual(result["detected_code"], "mixed")
        self.assertTrue(result["is_mixed"])
        self.assertTrue(result["requires_warning"])

    def test_garbled_pdf_text_detected_and_suggests_reexport(self):
        garbled_cid = "(cid:12)(cid:45)(cid:89)(cid:102)(cid:33) (cid:77)(cid:18)(cid:99) ### $$$"
        res_cid = self.detector.detect_language(garbled_cid)
        self.assertEqual(res_cid["detected_code"], "garbled")
        self.assertTrue(res_cid["is_garbled"])
        self.assertTrue(res_cid["requires_warning"])
        self.assertIn("export", res_cid["recommendation"].lower())
        self.assertIn("pdf", res_cid["recommendation"].lower())

        garbled_pua = "\ufffd\ufffd\ufffd\ue001\ue002\ue003 \ufffd\ufffd\ue010\ue011"
        res_pua = self.detector.detect_language(garbled_pua)
        self.assertEqual(res_pua["detected_code"], "garbled")
        self.assertTrue(res_pua["is_garbled"])
        self.assertTrue(res_pua["requires_warning"])

    def test_logs_only_detected_language_code_never_content(self):
        secret_content = "UNIQUE_RESUME_SECRET_TOKEN_98765 Experience Skills Projects Education Python"
        with self.assertLogs("utils.resume_language_detector", level="INFO") as cm:
            res = self.detector.detect_language(secret_content)

        joined = "\n".join(cm.output)
        self.assertIn(f"detected_code={res['detected_code']}", joined)
        self.assertNotIn("UNIQUE_RESUME_SECRET_TOKEN_98765", joined)

    def test_ui_warning_and_endpoint_support_file_upload(self):
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="languagePreflightWarning"', index_html)
        self.assertIn('id="acknowledgeLanguageWarningBtn"', index_html)
        self.assertIn("Continue anyway", index_html)
        self.assertIn("/api/resume/detect-language", index_html)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn('request.files.get("resume")', analysis_py)


if __name__ == "__main__":
    unittest.main()
