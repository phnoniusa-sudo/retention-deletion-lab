import copy
import os

import pytest

os.environ["RDL_NO_CORE"] = "1"  # public tests never depend on the private core

from retention_deletion_lab.common import load_scenario  # noqa: E402


@pytest.fixture
def good():
    return copy.deepcopy(load_scenario("lumen_retention_remediated"))


@pytest.fixture
def base():
    return copy.deepcopy(load_scenario("lumen_retention_baseline"))


def by_id(items, id_):
    return next(x for x in items if x["id"] == id_)
