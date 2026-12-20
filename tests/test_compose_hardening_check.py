from utils.compose_hardening_check import audit_compose_service


def test_audit_compose_service():
    findings = audit_compose_service("web", {"privileged": True})
    assert any("privileged" in f for f in findings)
