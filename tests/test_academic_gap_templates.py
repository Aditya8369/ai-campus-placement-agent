from utils.academic_gap_templates import list_gap_template_keys, render_gap_template


def test_render_gap_template():
    assert "health" in list_gap_template_keys()
    text = render_gap_template("backlog_cleared", subject="DBMS")
    assert "DBMS" in text
