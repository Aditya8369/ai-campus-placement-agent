from utils.sql_window_practice import get_sql_window_questions


def test_sql_window_questions():
    qs = get_sql_window_questions()
    assert any(q["function"] == "LAG()" for q in qs)
