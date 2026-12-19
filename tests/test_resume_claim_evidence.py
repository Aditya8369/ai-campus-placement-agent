from utils.resume_claim_evidence import review_resume_claims


def test_review_resume_claims():
    res = review_resume_claims(["Improved API latency by 40%", "Worked on backend"])
    assert res[0]["has_evidence"] is True
    assert res[1]["has_evidence"] is False
