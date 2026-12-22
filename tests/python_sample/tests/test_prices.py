import os
import random
import socket
import subprocess
import sys

import pytest
from shop import prices


def test_pure():
    assert prices.total([1, 2, -3], 50) == 1.5


def test_plain_and_inner():
    assert prices.plain(prices.outer(1)) == 1


def test_clock():
    assert prices.now() > 0


def test_chance():
    assert prices.drawn() < 1


def test_seeded_is_not_chance():
    assert random.Random(5).random() == random.Random(5).random()


def test_thread():
    prices.in_a_thread(lambda: None)


def test_thread_again():
    prices.in_a_thread(lambda: None)


def test_reads_beside():
    with open(os.path.join(os.path.dirname(__file__), "data.txt")) as f:
        assert f.read() == "one\n"


def test_writes(tmp_path):
    prices.saved(tmp_path / "x", "y")


def test_network():
    socket.socket().close()


def test_process():
    subprocess.run([sys.executable, "-c", "pass"], check=True)


@pytest.fixture(scope="module")
def table():
    with open(os.path.join(os.path.dirname(__file__), "data.txt")) as f:
        return f.read()


def test_fixture_first(table):
    assert table


def test_fixture_second(table):
    assert table


def test_captured(capsys):
    print("x")
    assert capsys.readouterr().out == "x\n"


def test_late_import():
    import colorsys
    assert colorsys


def test_fails():
    assert False


@pytest.mark.xfail
def test_expected_to_fail():
    assert False


@pytest.mark.skip
def test_skipped():
    pass
