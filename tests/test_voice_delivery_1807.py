"""Tests for client-side Web Speech delivery metrics and filler/WPM counting (#1807)."""

import os
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.speech_analysis_service import analyze_speech_metrics


class SpeechDeliveryCountingTests(unittest.TestCase):
    def test_clean_transcript_has_zero_fillers_and_balanced_wpm(self) -> None:
        # 25 words spoken over 10 seconds -> 150.0 WPM (balanced pace)
        transcript = (
            "I designed and implemented a microservice architecture using Python and Docker "
            "which reduced deployment latency across three staging clusters and improved uptime."
        )
        # 22 words in 10 seconds -> 132.0 WPM
        result = analyze_speech_metrics(transcript, duration_seconds=10.0)
        self.assertTrue(result["success"])
        self.assertEqual(result["total_words"], 22)
        self.assertEqual(result["filler_count"], 0)
        self.assertEqual(result["filler_words"], {})
        self.assertEqual(result["words_per_minute"], 132.0)
        self.assertTrue(any("132.0 WPM" in tip for tip in result["simple_tips"]))
        self.assertIn("without storing or uploading raw audio", result["privacy_notice"])

    def test_filler_word_counting_for_um_like_you_know(self) -> None:
        transcript = (
            "Um, so like, I worked on the database query planner and, you know, "
            "um, it was like basically twice as fast after indexing."
        )
        result = analyze_speech_metrics(transcript, duration_seconds=12.0)
        self.assertTrue(result["success"])
        self.assertEqual(result["filler_words"]["um"], 2)
        self.assertEqual(result["filler_words"]["like"], 2)
        self.assertEqual(result["filler_words"]["you know"], 1)
        self.assertEqual(result["filler_words"]["basically"], 1)
        self.assertEqual(result["filler_count"], 6)
        self.assertGreater(result["words_per_minute"], 100.0)
        self.assertTrue(
            any("filler" in tip.lower() for tip in result["simple_tips"]),
            "Expected gentle suggestion regarding filler words",
        )

    def test_fast_and_slow_wpm_produce_appropriate_gentle_suggestions(self) -> None:
        # 20 words in 6 seconds -> 200.0 WPM (fast)
        fast_text = "We migrated the legacy billing service to an asynchronous event bus and monitored throughput carefully every day."
        fast_res = analyze_speech_metrics(fast_text, duration_seconds=5.4)
        self.assertGreater(fast_res["words_per_minute"], 165.0)
        self.assertTrue(any("slowing down" in tip.lower() for tip in fast_res["simple_tips"]))

        # 18 words in 15 seconds -> 72.0 WPM (slow)
        slow_res = analyze_speech_metrics(fast_text, duration_seconds=15.0)
        self.assertLess(slow_res["words_per_minute"], 110.0)
        self.assertTrue(any("tempo" in tip.lower() for tip in slow_res["simple_tips"]))

    def test_empty_or_punctuation_transcript_handled_safely(self) -> None:
        empty_res = analyze_speech_metrics("")
        self.assertFalse(empty_res["success"])

        punct_res = analyze_speech_metrics("   ...   ")
        self.assertTrue(punct_res["success"])
        self.assertEqual(punct_res["total_words"], 0)
        self.assertEqual(punct_res["filler_count"], 0)
        self.assertEqual(punct_res["words_per_minute"], 0.0)

    def test_client_speech_metrics_module_is_local_only_and_optional_browser_guarded(self) -> None:
        metrics_js = (PROJECT_ROOT / "static" / "js" / "modules" / "speech_metrics.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("export function analyzeTranscriptDelivery", metrics_js)
        self.assertIn("export function formatFillerBreakdown", metrics_js)
        self.assertIn('"um"', metrics_js)
        self.assertIn('"like"', metrics_js)
        self.assertIn('"you know"', metrics_js)
        # Ensure pure client-side transcript module performs zero network requests
        self.assertNotIn("fetch(", metrics_js)
        self.assertNotIn("XMLHttpRequest", metrics_js)
        self.assertNotIn("sendBeacon", metrics_js)

        interview_js = (PROJECT_ROOT / "static" / "js" / "modules" / "interview.js").read_text(
            encoding="utf-8"
        )
        self.assertIn('from "./speech_metrics.js"', interview_js)
        self.assertIn("window.SpeechRecognition || window.webkitSpeechRecognition", interview_js)
        self.assertIn("if (SpeechRecognition)", interview_js)
        self.assertIn("unsupportedBrowserNotice", interview_js)
        self.assertIn("voiceLiveFillersBreakdown", interview_js)

        interview_html = (PROJECT_ROOT / "templates" / "interview.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("voiceLiveWpm", interview_html)
        self.assertIn("voiceLiveFillers", interview_html)
        self.assertIn("voiceLiveFillersBreakdown", interview_html)
        self.assertIn("voiceSimpleTipsText", interview_html)
        self.assertIn("unsupportedBrowserNotice", interview_html)
        self.assertIn("No voice audio is uploaded or stored", interview_html)


if __name__ == "__main__":
    unittest.main()
