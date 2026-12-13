"""README.md covers every setting, flag and secret name (Phase 5 D9). Reads files only."""

import re
from pathlib import Path

import pytest
import yaml

from slt_alert.main import DUMP_READS, REQUIRED_VARS, build_parser

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text()


def key_paths(data, prefix=""):
    """'timezone', 'thresholds.main', … for every leaf of the loaded config."""
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            yield from key_paths(value, path + ".")
        else:
            yield path


CONFIG_KEYS = list(key_paths(yaml.safe_load((ROOT / "config.yaml").read_text())))


@pytest.mark.parametrize("key", CONFIG_KEYS)
def test_every_config_key_is_documented(key):
    assert f"`{key}`" in README


def flags():
    return [opt for action in build_parser()._actions for opt in action.option_strings
            if opt.startswith("--") and opt != "--help"]


@pytest.mark.parametrize("flag", flags())
def test_every_flag_is_documented(flag):
    assert flag in README


@pytest.mark.parametrize("choice", sorted(DUMP_READS))
def test_every_dump_choice_is_documented(choice):
    assert f"--dump {choice}" in README


@pytest.mark.parametrize("name", [*REQUIRED_VARS, "HEALTHCHECK_URL"])
def test_every_setting_name_is_documented(name):
    assert f"`{name}`" in README


def test_three_mermaid_diagrams():
    assert README.count("```mermaid") == 3


@pytest.mark.parametrize("pattern", [
    r"hc-ping\.com/[0-9a-f]{8}-",   # a real healthchecks.io UUID
    r"bot\d+:[A-Za-z0-9_-]{20,}",   # a real Telegram bot token
    r"\b94\d{9}\b",                 # a real subscriber number
    r"github_pat_[A-Za-z0-9_]{20,}",  # a real GitHub token
])
def test_no_secret_looking_value(pattern):
    assert not re.search(pattern, README)


def test_outside_timer_setup():
    """cron-job.org presses "Run workflow" hourly; GitHub's own timer never started."""
    assert "cron-job.org" in README
    assert "/actions/workflows/check.yml/dispatches" in README
    assert "Read and write" in README
    assert "17 * * * *" in README


def test_public_repo_basics():
    """Public repo: MIT license, an unofficial note up top, and a private copy from the template."""
    assert (ROOT / "LICENSE").read_text().startswith("MIT License")
    assert "Unofficial" in README.split("## ")[0]
    assert "Use this template" in README
    assert "MIT" in README
