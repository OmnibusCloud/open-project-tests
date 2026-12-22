import pytest
import yaml


@pytest.fixture
def table_of_yaml():
    return yaml.load("a: 1", Loader=yaml.SafeLoader)
