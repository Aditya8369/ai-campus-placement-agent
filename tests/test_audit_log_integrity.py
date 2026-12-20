from utils.audit_log_integrity import compute_entry_hash, verify_audit_chain


def test_verify_audit_chain():
    prev = "0" * 64
    e1 = {"action": "login"}
    h1 = compute_entry_hash(e1, prev)
    chain = [{"entry": e1, "prev_hash": prev, "hash": h1}]
    assert verify_audit_chain(chain) is True
    chain[0]["entry"] = {"action": "tampered"}
    assert verify_audit_chain(chain) is False
