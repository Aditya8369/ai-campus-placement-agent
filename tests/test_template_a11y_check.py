from utils.template_a11y_check import find_images_missing_alt


def test_find_images_missing_alt():
    html = '<img src="a.png" alt="ok"><img src="b.png">'
    missing = find_images_missing_alt(html)
    assert len(missing) == 1
    assert 'b.png' in missing[0]
