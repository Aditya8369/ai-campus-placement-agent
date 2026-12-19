from utils.offer_eligibility_planner import check_offer_eligibility


def test_offer_eligibility_upgrade():
    assert check_offer_eligibility([6.0], 9.0, upgrade_multiplier=1.5)["eligible"] is True
    assert check_offer_eligibility([6.0], 8.0, upgrade_multiplier=1.5)["eligible"] is False


def test_offer_eligibility_max_limit():
    assert check_offer_eligibility([6.0, 10.0], 20.0, max_offers=2)["eligible"] is False
