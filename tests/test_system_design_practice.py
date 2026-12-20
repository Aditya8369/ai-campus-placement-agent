from utils.system_design_practice import get_design_components


def test_get_design_components():
    comps = get_design_components("url_shortener")
    assert "Cache" in comps
