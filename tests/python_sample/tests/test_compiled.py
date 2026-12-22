import markupsafe
import numpy


def test_does_without_its_compiled_part():
    assert markupsafe.escape("<") == "&lt;"


def test_array():
    assert numpy.arange(3).sum() == 3
