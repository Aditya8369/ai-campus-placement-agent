from utils.campus_drive_tracker import summarize_drive_rounds


def test_summarize_drive_rounds():
    res = summarize_drive_rounds([
        {"name": "OA", "status": "passed"},
        {"name": "Tech 1", "status": "pending"},
    ])
    assert res == {"total": 2, "passed": 1, "failed": 0, "pending": 1}
