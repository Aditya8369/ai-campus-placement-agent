from utils.io_reference import get_io_snippet


def test_get_io_snippet():
    assert "stdin" in get_io_snippet("python")
    assert "sync_with_stdio" in get_io_snippet("cpp")
