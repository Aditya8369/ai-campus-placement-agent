"""Schema validation tests for higher studies and core branch datasets (#2595)."""

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_higher_studies_paths_json_valid():
    path = DATA_DIR / "higher_studies_paths.json"
    assert path.exists(), "data/higher_studies_paths.json must exist"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, (dict, list)) and len(data) > 0


def test_core_branch_tracks_json_valid():
    path = DATA_DIR / "core_branch_tracks.json"
    assert path.exists(), "data/core_branch_tracks.json must exist"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, (dict, list)) and len(data) > 0
