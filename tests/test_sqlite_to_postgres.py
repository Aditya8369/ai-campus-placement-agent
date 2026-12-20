from utils.sqlite_to_postgres import map_sqlite_type


def test_map_sqlite_type():
    assert map_sqlite_type("INTEGER") == "BIGINT"
    assert map_sqlite_type("BLOB") == "BYTEA"
