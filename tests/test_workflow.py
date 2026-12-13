"""The hourly workflow file (Phase 4 D9, D10). Reads YAML only; runs nothing."""

from pathlib import Path

import pytest
import yaml

from slt_alert.main import REQUIRED_VARS

WORKFLOW = Path(__file__).parent.parent / ".github" / "workflows" / "check.yml"


@pytest.fixture(scope="module")
def flow():
    return yaml.safe_load(WORKFLOW.read_text())


@pytest.fixture(scope="module")
def job(flow):
    (only,) = flow["jobs"].values()
    return only


def triggers(flow):
    return flow.get("on", flow.get(True))   # YAML 1.1 reads a bare `on` key as True


def step(job, uses=None, name=None):
    matches = [s for s in job["steps"]
               if (uses and s.get("uses", "").startswith(uses)) or (name and s.get("name") == name)]
    assert len(matches) == 1, (uses, name)
    return matches[0]


def test_started_only_by_run_workflow_with_manual_inputs(flow):
    # No `schedule`: cron-job.org presses Run hourly, and a public repo's scheduled
    # workflow is switched off after 60 days without a commit (dispatch included).
    on = triggers(flow)
    assert set(on) == {"workflow_dispatch"}
    inputs = on["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"now", "dry_run"}
    assert all(i["type"] == "boolean" and i["default"] is False for i in inputs.values())


def test_no_overlap_read_only_and_short(flow, job):
    assert flow["concurrency"] == {"group": "slt-check", "cancel-in-progress": False}
    assert flow["permissions"] == {"contents": "read"}
    assert job["timeout-minutes"] == 5


def test_run_step_gets_every_value_from_secrets(job):
    run = step(job, name="Check usage")
    assert "python -m slt_alert.main" in run["run"]
    refs = {name: value for name, value in run["env"].items()
            if "secrets." in str(value) or "vars." in str(value)}
    assert set(refs) == set(REQUIRED_VARS) | {"HEALTHCHECK_URL"}
    for name, value in refs.items():
        assert value == f"${{{{ secrets.{name} }}}}"   # vars are printed in public logs


def test_inputs_reach_the_run_through_env_not_inline(job):
    run = step(job, name="Check usage")
    assert "${{" not in run["run"]
    assert "--now" in run["run"] and "--dry-run" in run["run"]


def test_state_restored_before_the_run_and_saved_after(job):
    names = [s.get("name") or s.get("uses") for s in job["steps"]]
    restore = step(job, uses="actions/cache/restore@v4")
    save = step(job, uses="actions/cache/save@v4")
    assert names.index(restore["name"]) < names.index("Check usage") < names.index(save["name"])
    assert restore["with"]["path"] == save["with"]["path"] == "state.json"
    assert restore["with"]["restore-keys"].strip() == "slt-state-"
    assert "github.run_id" in restore["with"]["key"]      # never an exact hit: newest prefix wins


def test_state_saved_only_when_changed_even_after_a_failure(job):
    save = step(job, uses="actions/cache/save@v4")
    assert "always()" in save["if"] and "changed == 'true'" in save["if"]
    key = save["with"]["key"]
    assert key.startswith("slt-state-")
    assert "github.run_number" in key and "github.run_attempt" in key
    assert "always()" in step(job, name="Did state change")["if"]


def test_no_secret_is_echoed(job):
    for s in job["steps"]:
        text = s.get("run", "")
        assert "secrets." not in text and "echo $" not in text.replace('"$GITHUB_OUTPUT"', "")
