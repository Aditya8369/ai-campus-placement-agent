from utils.engineering_reading_list import get_reading_list


def test_get_reading_list_filter():
    assert len(get_reading_list()) >= 4
    assert all(i["topic"] == "systems" for i in get_reading_list("systems"))
