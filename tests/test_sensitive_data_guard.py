from utils.sensitive_data_guard import find_sensitive_keys


def test_find_sensitive_keys():
    assert find_sensitive_keys({"user": {"name": "Ada"}}) == []
    assert find_sensitive_keys({"user": {"password_hash": "xxx"}}) == ["user.password_hash"]
