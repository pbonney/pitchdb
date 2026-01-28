import json
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_schedule():
    return json.loads((FIXTURES_DIR / "sample_schedule.json").read_text())


@pytest.fixture
def sample_live_feed():
    return json.loads((FIXTURES_DIR / "sample_live_feed.json").read_text())
