import json
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def load_fixture():
    def _load(name: str):
        with open(FIXTURES_DIR / name, encoding="utf-8") as f:
            return json.load(f)
    return _load
