import attr
import yaml


def test_outside_pure():
    @attr.define
    class A:
        x: int = 1
    assert A().x == 1


def test_outside_compiled():
    assert yaml.load("a: 1", Loader=yaml.CSafeLoader) == {"a": 1}
