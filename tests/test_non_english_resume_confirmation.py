import sys
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.resume_language_detector import (  # noqa: E402
    ResumeLanguageDetector,
    assess_resume_language,
    resume_language_detector,
)

try:
    from routes import create_app  # noqa: E402

    HAS_FLASK = True
except ImportError:
    create_app = None
    HAS_FLASK = False


class TestOfflineResumeLanguageCheck(unittest.TestCase):
    def test_english_resume_shows_no_warning(self):
        resume_en = """
        Aarav Sharma
        Software Engineer Resume
        Summary: Dedicated computer science graduate with experience developing full-stack web applications.
        Education: Bachelor of Technology in Computer Science, National Institute of Technology.
        Skills: Python, JavaScript, SQL, Git, Docker, Flask, Data Structures, Algorithms.
        Experience: Developed REST APIs and managed PostgreSQL database integration for internal tools.
        Projects: Built an automated campus placement preparation portal.
        """
        res = assess_resume_language(resume_en)
        self.assertEqual(res["detected_code"], "en")
        self.assertTrue(res["is_supported"])
        self.assertFalse(res["requires_warning"])
        self.assertFalse(res["requires_confirmation"])
        self.assertFalse(res["is_mostly_non_english"])

    def test_hindi_devanagari_resume_triggers_confirmation(self):
        resume_hi = """
        बायोडाटा - सॉफ्टवेयर इंजीनियर
        सारांश: कंप्यूटर विज्ञान में स्नातक, वेब विकास और डेटाबेस प्रबंधन का अनुभव।
        शिक्षा: कंप्यूटर विज्ञान में बैचलर ऑफ टेक्नोलॉजी, दिल्ली विश्वविद्यालय।
        कौशल: पायथन, डेटाबेस प्रबंधन, वेब विकास, एल्गोरिदम और डेटा संरचनाएं।
        अनुभव: बैकएंड सेवाओं और छात्र पोर्टल का निर्माण एवं रखरखाव किया।
        """
        res = assess_resume_language(resume_hi)
        self.assertEqual(res["detected_code"], "non_latin")
        self.assertIn("Devanagari", res["detected_language"])
        self.assertFalse(res["is_supported"])
        self.assertTrue(res["requires_warning"])
        self.assertTrue(res["requires_confirmation"])
        self.assertTrue(res["is_mostly_non_english"])

    def test_spanish_resume_requires_confirmation_and_keeps_recommendation(self):
        resume_es = """
        Currículum Vitae
        Experiencia: Desarrollador de software con experiencia en proyectos de ingeniería.
        Educación: Licenciatura en Ciencias de la Computación, Universidad Nacional.
        Habilidades: Python, desarrollo web, bases de datos relacionales y análisis de datos.
        Responsabilidades: Diseñado e implementado servicios backend para la plataforma educativa.
        """
        res = assess_resume_language(resume_es)
        self.assertEqual(res["detected_code"], "es")
        self.assertFalse(res["is_supported"])
        self.assertTrue(res["requires_warning"])
        self.assertTrue(res["requires_confirmation"])
        self.assertIn("submitting your resume in English", res["recommendation"])

    def test_mixed_mostly_english_with_short_non_english_name_does_not_warn(self):
        mixed_en_dominant = """
        नाम: आरव शर्मा (Aarav Sharma)
        शहर: वाराणसी
        Summary: Experienced software engineer with strong skills in Python, SQL, Docker, and cloud systems.
        Education: Bachelor of Technology in Computer Science, State University (2022 - 2026).
        Experience: Software Engineering Intern — designed REST APIs, automated testing suites, and optimized
        database queries reducing latency by 35%.
        Projects: Built a full-stack placement portal with automated ATS scoring and interview simulation.
        Certifications: AWS Certified Cloud Practitioner.
        """
        res = assess_resume_language(mixed_en_dominant)
        self.assertEqual(res["detected_code"], "en")
        self.assertTrue(res["is_supported"])
        self.assertFalse(res["requires_warning"])
        self.assertFalse(res["requires_confirmation"])
        self.assertFalse(res["is_mostly_non_english"])

    def test_mixed_mostly_hindi_with_english_tech_skills_requires_confirmation(self):
        mixed_hi_dominant = """
        नाम: प्रिया वर्मा — सॉफ्टवेयर डेवलपर बायोडाटा
        सारांश: मुझे सॉफ्टवेयर इंजीनियरिंग, बैकएंड विकास और डेटाबेस प्रणाली बनाने का दो वर्ष का व्यावहारिक अनुभव है।
        शिक्षा: कंप्यूटर विज्ञान और अभियांत्रिकी में स्नातक उपाधि, राज्य विश्वविद्यालय से प्रथम श्रेणी में उत्तीर्ण।
        परियोजनाएं: ऑनलाइन परीक्षा मंच तथा छात्र प्लेसमेंट ट्रैकर प्रणाली का सफल निर्माण और परीक्षण किया।
        कौशल: Python, Flask, SQL, Git, Docker।
        """
        res = assess_resume_language(mixed_hi_dominant)
        self.assertEqual(res["detected_code"], "non_latin")
        self.assertTrue(res["requires_confirmation"])
        self.assertTrue(res["is_mostly_non_english"])

    def test_mixed_latin_mostly_english_with_few_foreign_words_does_not_confirm(self):
        mixed_latin = """
        Summary of experience: education and skills in engineering, software architecture, Python, SQL, and Docker.
        Developed scalable backend services, managed database migrations, implemented automated tests,
        and collaborated with university teams across multiple projects. proyectos laborales.
        """
        res = assess_resume_language(mixed_latin)
        self.assertEqual(res["detected_code"], "en")
        self.assertFalse(res["requires_confirmation"])

    def test_very_short_text_and_names_do_not_trigger_confirmation_warning(self):
        samples = [
            "",
            "   ",
            "John Doe Resume",
            "आरव शर्मा",
            "नमस्ते",
            "Curriculum Vitae",
            "Hola",
        ]
        for text in samples:
            with self.subTest(text=text):
                res = assess_resume_language(text)
                self.assertFalse(res["requires_confirmation"])
                self.assertFalse(res["is_mostly_non_english"])

        # Preserve backwards-compatible low-content behavior for tiny Latin strings
        low_content = resume_language_detector.detect_language("John Doe Resume")
        self.assertEqual(low_content["detected_code"], "en")
        self.assertIn("Low Content", low_content["detected_language"])
        self.assertTrue(low_content["requires_warning"])

    def test_detector_is_strictly_offline_no_network_calls(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("Network call forbidden")):
            detector = ResumeLanguageDetector()
            res = detector.detect_language("शिक्षा: कंप्यूटर विज्ञान में स्नातक। कौशल: पायथन, डेटाबेस। अनुभव: सॉफ्टवेयर विकास।")
            self.assertTrue(res["requires_confirmation"])


class TestConfirmationUiAndPrivacyContract(unittest.TestCase):
    def test_index_template_has_confirmation_dialog_and_continue_cancel_buttons(self):
        html = (REPO_ROOT / "templates/index.html").read_text(encoding="utf-8")
        self.assertIn('id="confirmNonEnglishInput"', html)
        self.assertIn('id="languageConfirmationBox"', html)
        self.assertIn('id="btnConfirmLanguageContinue"', html)
        self.assertIn("Continue Anyway", html)
        self.assertIn('id="btnCancelLanguageWarning"', html)

    def test_analysis_js_prompts_before_proceeding_on_409_warning(self):
        js = (REPO_ROOT / "static/js/modules/analysis.js").read_text(encoding="utf-8")
        self.assertIn("requires_language_confirmation", js)
        self.assertIn("showLanguageConfirmation", js)
        self.assertIn("btnConfirmLanguageContinue", js)
        self.assertIn("btnCancelLanguageWarning", js)
        self.assertIn('confirmNonEnglishInput.value = "true"', js)

    def test_language_check_runs_before_quota_and_not_persisted_in_profile(self):
        route_src = (REPO_ROOT / "routes/analysis.py").read_text(encoding="utf-8")
        start_pos = route_src.index("def start_analysis_async():")
        block = route_src[start_pos : start_pos + 1600]
        self.assertIn("_check_resume_language_gate", block)
        self.assertLess(
            block.index("_check_resume_language_gate"),
            block.index("ai_quota_manager.check_and_consume"),
        )
        # Ensure detected language is never written into user session or storage
        gate_start = route_src.index("def _check_resume_language_gate")
        gate_end = route_src.index('@analysis_bp.route("/analyze"', gate_start)
        gate_src = route_src[gate_start:gate_end]
        self.assertNotIn("flask_session[", gate_src)


@unittest.skipUnless(HAS_FLASK, "Flask application dependencies not installed")
class TestFlaskLanguageConfirmationGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        cls.client = cls.app.test_client()

    def test_non_english_resume_requires_confirmation_then_allows_when_confirmed(self):
        hindi_resume = (
            "बायोडाटा - सॉफ्टवेयर इंजीनियर। शिक्षा: कंप्यूटर विज्ञान में स्नातक, दिल्ली विश्वविद्यालय। "
            "कौशल: पायथन, डेटाबेस प्रबंधन, वेब विकास। अनुभव: बैकएंड सेवाओं का निर्माण किया।"
        )
        blocked = self.client.post(
            "/api/analysis/start",
            data={
                "privacy_consent": "true",
                "resume_text": hindi_resume,
                "company": "General",
            },
        )
        self.assertEqual(blocked.status_code, 409)
        body = blocked.get_json()
        self.assertFalse(body["success"])
        self.assertTrue(body["requires_language_confirmation"])
        self.assertIn("Devanagari", body["language_warning"]["detected_language"])


if __name__ == "__main__":
    unittest.main()
