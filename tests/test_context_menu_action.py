from utils.context_menu_action import build_context_menu_action


def test_build_context_menu_action_success():
    res = build_context_menu_action("Backend Engineer role", "https://example.com/job/1")
    assert res["ok"] is True
    assert res["action"] == "analyze_selection"
    assert res["source_url"] == "https://example.com/job/1"


def test_build_context_menu_action_empty():
    assert build_context_menu_action("   ")["ok"] is False
