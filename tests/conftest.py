import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Torx_Coder"))

from workspace import Workspace


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    workspace = Workspace()
    workspace.root = tmp_path.resolve()
    return workspace


@pytest.fixture
def workspace_root(tmp_path):
    return tmp_path.resolve()
