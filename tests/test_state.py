"""state.json load/save (Phase 3a, plan 3.1, D18)."""

import json

import pytest

from slt_alert import state

FULL = {
    "cycle": "31-Dec",
    "pending_cycle": None,
    "levels": {"main": 0, "extra_gb": 1, "addons": 0},
    "main_used": 11.9,
    "last_summary": "2026-12-06",
}


def test_missing_file_is_empty_state(tmp_path):
    assert state.load(tmp_path / "state.json") == {}


def test_round_trip(tmp_path):
    path = tmp_path / "state.json"
    state.save(path, FULL)
    assert state.load(path) == FULL


def test_saved_file_is_sorted_indented_and_leaves_no_tmp(tmp_path):
    path = tmp_path / "state.json"
    state.save(path, FULL)
    assert path.read_text() == json.dumps(FULL, indent=2, sort_keys=True) + "\n"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("text", ["{oops", "[]", "42", ""])
def test_unreadable_state_starts_fresh_with_warning(tmp_path, capsys, text):
    path = tmp_path / "state.json"
    path.write_text(text)
    assert state.load(path) == {}
    assert capsys.readouterr().err.strip() == "Warning: state.json unreadable, starting fresh"
