from utils.serializability_practice import is_conflict_serializable


def test_conflict_serializable():
    res = is_conflict_serializable([("T1", "W", "X"), ("T2", "R", "X"), ("T2", "W", "Y")])
    assert res["serializable"] is True
    assert res["precedence_graph"]["T1"] == ["T2"]


def test_conflict_cycle():
    res = is_conflict_serializable([("T1", "R", "X"), ("T2", "W", "X"), ("T2", "R", "Y"), ("T1", "W", "Y")])
    assert res["serializable"] is False
