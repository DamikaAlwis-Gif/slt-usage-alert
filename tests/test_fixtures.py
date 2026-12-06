"""Guard: committed fixtures must never contain personal identifiers (D17)."""

import re
from pathlib import Path

import pytest

from slt_alert.main import load_env

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*"))
PATTERNS = {
    "subscriber id (94…)": re.compile(r"94\d{9}"),
    "local phone number (0…)": re.compile(r"\b0\d{9}\b"),
    "email address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "JWT-like token": re.compile(r"eyJ[\w-]{10,}"),
}


def test_there_are_fixtures():
    assert FIXTURES


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_has_no_identifier_patterns(path):
    text = path.read_text()
    for what, pattern in PATTERNS.items():
        assert not pattern.search(text), f"{path.name} contains a {what}"


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_has_no_local_env_values(path):
    env = load_env(Path(__file__).parent.parent / ".env")  # only exists on a developer machine
    values = [env.get(k, "") for k in ("SLT_USERNAME", "SLT_PASSWORD", "SLT_SUBSCRIBER_ID")]
    if values[2].startswith("94"):
        values.append("0" + values[2][2:])
    text = path.read_text().lower()
    for value in values:
        if len(value) >= 4:
            assert value.lower() not in text, f"{path.name} contains a value from .env"
