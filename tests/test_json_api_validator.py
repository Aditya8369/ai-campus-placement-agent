from utils.json_api_validator import validate_json_content_type, validate_required_fields


def test_json_api_validator():
    assert validate_json_content_type("application/json; charset=utf-8") is True
    assert validate_json_content_type("text/plain") is False
    assert validate_required_fields({"name": "Ada"}, ["name"]) == (True, [])
    assert validate_required_fields({}, ["name"]) == (False, ["name"])
