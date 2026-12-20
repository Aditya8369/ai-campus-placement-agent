from utils.live_coding_checklist import LIVE_CODING_STEPS, score_live_coding_checklist


def test_score_live_coding_checklist():
    res = score_live_coding_checklist(LIVE_CODING_STEPS[:2])
    assert res["completed"] == 2
    assert res["total"] == 5
