from utils.binary_practice import describe_integer


def test_describe_integer():
    res = describe_integer(-1, bits=8)
    assert res["twos_complement"] == "11111111"
    assert res["hex"] == "0xff"
