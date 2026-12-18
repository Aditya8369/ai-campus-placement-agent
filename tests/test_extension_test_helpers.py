from utils.extension_test_helpers import normalize_extension_message


def test_normalize_extension_message_valid():
    res = normalize_extension_message({"action": "extract_jd", "text": "  Python developer  "})
    assert res == {"ok": True, "action": "extract_jd", "text": "Python developer", "length": 16}


def test_normalize_extension_message_invalid():
    assert normalize_extension_message(None)["ok"] is False
    assert normalize_extension_message({"text": "hi"})["ok"] is False
