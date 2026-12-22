from shop import prices


def test_beside_a_conftest():
    assert prices.total([1]) == 1


def test_uses_its_fixture(table_of_yaml):
    assert table_of_yaml == {"a": 1}
