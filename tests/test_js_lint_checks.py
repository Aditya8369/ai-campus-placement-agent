from utils.js_lint_checks import check_js_hygiene


def test_check_js_hygiene():
    issues = check_js_hygiene("if (a == b) {\n  debugger;\n}")
    assert len(issues) == 2
