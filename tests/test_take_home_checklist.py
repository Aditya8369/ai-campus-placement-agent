from utils.take_home_checklist import DEFAULT_TAKE_HOME_ITEMS, check_take_home_readiness


def test_check_take_home_readiness():
    assert check_take_home_readiness(DEFAULT_TAKE_HOME_ITEMS)["ready_to_submit"] is True
    assert check_take_home_readiness([])["ready_to_submit"] is False
