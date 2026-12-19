from utils.education_cost_calculator import compare_education_options


def test_compare_education_options():
    ranked = compare_education_options([
        {"name": "Option A", "tuition": 10000, "living": 5000, "scholarship": 2000},
        {"name": "Option B", "tuition": 8000, "living": 4000, "scholarship": 3000},
    ])
    assert ranked[0]["name"] == "Option B"
    assert ranked[0]["net_cost"] == 9000.0
