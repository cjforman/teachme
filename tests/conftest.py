import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "demo_unit"
sys.path.insert(0, str(ROOT))


@pytest.fixture
def unit(tmp_path):
    """A fresh copy of the demo unit with no events."""
    dest = tmp_path / "demo_unit"
    shutil.copytree(FIXTURE, dest, ignore=shutil.ignore_patterns("events.jsonl"))
    return dest
