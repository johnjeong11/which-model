import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from whichmodel import content  # noqa: E402


@pytest.fixture(scope="session")
def facts():
    return content.load_facts()


@pytest.fixture(scope="session")
def scenarios():
    return {s["id"]: s for s in content.load_scenarios()}
