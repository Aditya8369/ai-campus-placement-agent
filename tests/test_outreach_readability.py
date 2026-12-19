from utils.outreach_readability import check_outreach_readability


def test_check_outreach_readability_flags_generic_greeting():
    res = check_outreach_readability("Dear Sir/Madam, I am writing to connect.")
    assert any("greeting" in s.lower() for s in res["suggestions"])
