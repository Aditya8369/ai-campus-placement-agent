from utils.profile_consistency import compare_years


def test_compare_years():
    res = compare_years("Intern 2023 - 2024", "Intern 2024 - 2025")
    assert res["only_in_resume"] == ["2023"]
    assert res["only_in_profile"] == ["2025"]
    assert res["matched"] == ["2024"]
