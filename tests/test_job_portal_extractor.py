from utils.job_portal_extractor import extract_clean_job_description, get_portal_selectors


def test_get_portal_selectors_known_and_unknown():
    assert get_portal_selectors("linkedin")
    assert get_portal_selectors("unknown") == []


def test_extract_clean_job_description_normalizes_and_truncates():
    res = extract_clean_job_description("Role:\r\n\r\n\r\nSoftware   Engineer\n\nDetails", max_chars=25)
    assert res["ok"] is True
    assert res["truncated"] is True
    assert len(res["text"]) <= 25


def test_extract_clean_job_description_empty():
    res = extract_clean_job_description("   \n  ")
    assert res["ok"] is False
