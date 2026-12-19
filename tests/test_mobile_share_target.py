from utils.mobile_share_target import parse_shared_job_payload


def test_parse_shared_job_payload_valid():
    res = parse_shared_job_payload(title="Intern", text="Python role", url="https://example.com")
    assert res["ok"] is True
    assert res["title"] == "Intern"


def test_parse_shared_job_payload_empty():
    assert parse_shared_job_payload()["ok"] is False
