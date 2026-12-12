import copy
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from slt_alert import main as main_mod
from slt_alert import slt, telegram
from tests.test_messages import REAL_SUMMARY

SLT_ENV = {
    "SLT_USERNAME": "someone@example.com",
    "SLT_PASSWORD": "pa55-word-never-shown",
    "SLT_SUBSCRIBER_ID": "94112345678",
    "SLT_CLIENT_ID": "client-123",
}

USAGE = {"isSuccess": True, "subscriberID": "94112345678",
         "dataBundle": {"my_package_summary": {"limit": "100.0", "used": "25.0", "volume_unit": "GB"}}}


@pytest.fixture
def fake_slt(monkeypatch):
    calls = {}

    def login(session, client_id, username, password, **kw):
        calls["login"] = (client_id, username, password)
        return "tok-abc"

    def get_usage(session, client_id, token, subscriber_id, **kw):
        calls["usage"] = (client_id, token, subscriber_id)
        return USAGE

    monkeypatch.setattr(slt, "login", login)
    monkeypatch.setattr(slt, "get_usage", get_usage)
    return calls


def run(args, environ, tmp_path):
    return main_mod.main(args, env_path=tmp_path / ".env", environ=environ)


def assert_no_secrets(out):
    for value in SLT_ENV.values():
        assert value not in out.out + out.err


def test_dump_needs_only_slt_vars_and_prints_masked_json(fake_slt, tmp_path, capsys):
    assert run(["--dump"], SLT_ENV, tmp_path) == 0
    out = capsys.readouterr()
    printed = json.loads(out.out)
    assert printed["subscriberID"] == "***"
    assert printed["dataBundle"] == USAGE["dataBundle"]
    assert fake_slt["login"] == ("client-123", "someone@example.com", "pa55-word-never-shown")
    assert fake_slt["usage"] == ("client-123", "tok-abc", "94112345678")
    assert_no_secrets(out)


def test_dump_reports_only_missing_slt_vars(fake_slt, tmp_path, capsys):
    env = {k: v for k, v in SLT_ENV.items() if k != "SLT_CLIENT_ID"}
    assert run(["--dump"], env, tmp_path) == 1
    assert capsys.readouterr().err.strip() == "Missing required environment variables: SLT_CLIENT_ID"


def test_plain_run_still_needs_telegram_vars(fake_slt, tmp_path, capsys):
    assert run([], SLT_ENV, tmp_path) == 1
    assert "TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID" in capsys.readouterr().err


def test_dump_rejected_login_prints_masked_response_and_fails(monkeypatch, tmp_path, capsys):
    body = {"accessToken": None, "errorMessage": "Invalid credentials for someone@example.com"}

    def login(*a, **kw):
        raise slt.SltError("Login rejected (HTTP 401): Invalid credentials for ***",
                           response={"http_status": 401, "body": body})

    monkeypatch.setattr(slt, "login", login)
    assert run(["--dump"], SLT_ENV, tmp_path) == 1
    out = capsys.readouterr()
    assert json.loads(out.out) == {"http_status": 401,
                                   "body": {"accessToken": None, "errorMessage": "***"}}
    assert out.err.strip() == "Dump failed: Login rejected (HTTP 401): Invalid credentials for ***"
    assert_no_secrets(out)


def test_dump_unavailable_has_no_body(monkeypatch, tmp_path, capsys):
    def login(*a, **kw):
        raise slt.SltUnavailable("Login: MySLT unavailable after 3 attempts (Timeout)")

    monkeypatch.setattr(slt, "login", login)
    assert run(["--dump"], SLT_ENV, tmp_path) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert "Dump failed: Login: MySLT unavailable" in out.err


@pytest.mark.parametrize("choice, fetcher", [("addons", "get_vas_bundles"), ("extragb", "get_extra_gb")])
def test_dump_other_replies_masked(choice, fetcher, fake_slt, monkeypatch, tmp_path, capsys):
    reply = {"isSuccess": True, "dataBundle": {"usageDetails": [
        {"name": "Youth Add-on (7 days)", "limit": "20.0", "used": "2.1",
         "subscriptionid": "2070010184"}]}, "subscriberID": "94112345678"}
    seen = {}

    def fetch(session, client_id, token, subscriber_id, **kw):
        seen["args"] = (client_id, token, subscriber_id)
        return reply

    monkeypatch.setattr(slt, fetcher, fetch)
    assert run(["--dump", choice], SLT_ENV, tmp_path) == 0
    out = capsys.readouterr()
    printed = json.loads(out.out)
    assert printed["subscriberID"] == "***"
    assert printed["dataBundle"]["usageDetails"][0]["subscriptionid"] == "***"
    assert printed["dataBundle"]["usageDetails"][0]["name"] == "Youth Add-on (7 days)"
    assert seen["args"] == ("client-123", "tok-abc", "94112345678")
    assert "usage" not in fake_slt
    assert_no_secrets(out)


def test_dump_usage_is_the_default(fake_slt, tmp_path, capsys):
    assert run(["--dump", "usage"], SLT_ENV, tmp_path) == 0
    assert json.loads(capsys.readouterr().out)["dataBundle"] == USAGE["dataBundle"]


@pytest.mark.parametrize("args", [["--dump", "nonsense"], ["--dump", "addons", "--now"]])
def test_dump_bad_choice_or_combination_is_rejected(args, fake_slt, tmp_path):
    with pytest.raises(SystemExit) as exc:
        run(args, SLT_ENV, tmp_path)
    assert exc.value.code == 2


# --- --now --dry-run (Phase 2, plan 1.3) ----------------------------------------

REAL = json.loads((Path(__file__).parent / "fixtures" / "usage_real.json").read_text())
NOW = datetime(2026, 12, 6, 7, 5, tzinfo=ZoneInfo("Asia/Colombo"))
CONFIG = """\
timezone: Asia/Colombo
thresholds: {main: [50, 75, 90, 100], addons: [75, 100], extra_gb_left: [10, 5, 2, 1, 0]}
summary: {after: "07:00"}
health: {alert_after_hours: 24}
buckets: [main, extra_gb, addons, bonus]
"""


@pytest.fixture
def real_slt(monkeypatch):
    monkeypatch.setattr(slt, "login", lambda *a, **kw: "tok-abc")
    monkeypatch.setattr(slt, "get_usage", lambda *a, **kw: copy.deepcopy(REAL))


def run_now(args, environ, tmp_path, config=CONFIG):
    config_path = tmp_path / "config.yaml"
    if config is not None:
        config_path.write_text(config)
    return main_mod.main(args, env_path=tmp_path / ".env", environ=environ,
                         config_path=config_path, now=NOW)


def test_now_dry_run_prints_summary_with_slt_vars_only(real_slt, tmp_path, capsys):
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert out.out == REAL_SUMMARY + "\n"
    assert out.err == ""
    assert_no_secrets(out)


def test_now_dry_run_follows_config_bucket_order(real_slt, tmp_path, capsys):
    config = CONFIG.replace("[main, extra_gb, addons, bonus]", "[addons, main]")
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path, config) == 0
    assert capsys.readouterr().out.splitlines()[3:5] == [
        "🟡 Add-ons: 6.6 of 20 GB left (67% used)",
        "🟢 Main: 28.1 of 40 GB left (29% used)",
    ]


def test_now_dry_run_missing_config_fails(real_slt, tmp_path, capsys):
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path, config=None) == 1
    out = capsys.readouterr()
    assert out.err.startswith("Config error: ")
    assert out.out == ""


def test_now_dry_run_read_failure_fails_loud(monkeypatch, tmp_path, capsys):
    def login(*a, **kw):
        raise slt.SltError("Login rejected (HTTP 401)")

    monkeypatch.setattr(slt, "login", login)
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path) == 1
    out = capsys.readouterr()
    assert out.err.strip() == "Read failed: Login rejected (HTTP 401)"
    assert out.out == ""
    assert_no_secrets(out)


@pytest.mark.parametrize("flag", ["--now", "--dry-run"])
def test_dump_cannot_be_combined(flag, fake_slt, tmp_path):
    with pytest.raises(SystemExit) as exc:
        run(["--dump", flag], SLT_ENV, tmp_path)
    assert exc.value.code == 2


def test_dry_run_alone_is_still_config_ok(fake_slt, tmp_path, capsys):
    assert run(["--dry-run"], SLT_ENV, tmp_path) == 0
    assert capsys.readouterr().out.strip() == "Config OK"


# --- --now sends (Phase 2, plan 3.1) ----------------------------------------------

FULL_ENV = {**SLT_ENV, "TELEGRAM_BOT_TOKEN": "111:bot-token-never-shown", "TELEGRAM_CHAT_ID": "4242"}


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def send(session, token, chat_id, text, **kw):
        calls.append((token, chat_id, text))

    monkeypatch.setattr(telegram, "send", send)
    return calls


def test_now_sends_the_summary(real_slt, sent, tmp_path, capsys):
    assert run_now(["--now"], FULL_ENV, tmp_path) == 0
    assert sent == [("111:bot-token-never-shown", "4242", REAL_SUMMARY)]
    out = capsys.readouterr()
    assert out.out.strip() == "Summary sent."
    assert "bot-token-never-shown" not in out.out + out.err


def test_now_needs_telegram_vars_but_dry_run_does_not(real_slt, sent, tmp_path, capsys):
    assert run_now(["--now"], SLT_ENV, tmp_path) == 1
    assert "TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID" in capsys.readouterr().err
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path) == 0
    assert sent == []


def test_dry_run_never_sends(real_slt, sent, tmp_path, capsys):
    assert run_now(["--now", "--dry-run"], FULL_ENV, tmp_path) == 0
    assert sent == []
    assert capsys.readouterr().out == REAL_SUMMARY + "\n"


def test_now_telegram_failure_fails_loud_without_token(real_slt, monkeypatch, tmp_path, capsys):
    def send(*a, **kw):
        raise telegram.TelegramError("Telegram send failed: HTTP 401 Unauthorized")

    monkeypatch.setattr(telegram, "send", send)
    assert run_now(["--now"], FULL_ENV, tmp_path) == 1
    out = capsys.readouterr()
    assert out.err.strip() == "Telegram send failed: HTTP 401 Unauthorized"
    assert out.out == ""
    assert "bot-token-never-shown" not in out.out + out.err
    assert_no_secrets(out)


# --- load_config (Phase 3a, plan 4.4, D21) -----------------------------------------

def write_config(tmp_path, text):
    path = tmp_path / "config.yaml"
    path.write_text(text)
    return path


def test_real_config_file_is_valid():
    config = main_mod.load_config(Path(__file__).parent.parent / "config.yaml")
    assert config["thresholds"]["extra_gb_left"] == [10, 5, 2, 1, 0]
    assert config["buckets"] == ["main", "extra_gb", "addons", "bonus"]


def test_test_config_is_valid(tmp_path):
    assert main_mod.load_config(write_config(tmp_path, CONFIG))["summary"]["after"] == "07:00"


@pytest.mark.parametrize("old, new, message", [
    ("main: [50, 75, 90, 100]", 'main: [50, "x"]', "thresholds.main"),
    ("main: [50, 75, 90, 100]", "main: [0]", "thresholds.main"),
    ("main: [50, 75, 90, 100]", "main: [101]", "thresholds.main"),
    ("main: [50, 75, 90, 100]", "main: []", "thresholds.main"),
    ("addons: [75, 100]", "addons: [true]", "thresholds.addons"),
    ("extra_gb_left: [10, 5, 2, 1, 0]", "extra_gb_left: [-1]", "thresholds.extra_gb_left"),
    ("extra_gb_left: [10, 5, 2, 1, 0]", "extra_gb_left: [5, x]", "thresholds.extra_gb_left"),
    ('after: "07:00"', "after: 7am", "summary.after"),
    ('after: "07:00"', 'after: "25:00"', "summary.after"),
    ("[main, extra_gb, addons, bonus]", "[main, night]", "buckets"),
])
def test_bad_config_values_are_rejected(tmp_path, old, new, message):
    assert old in CONFIG
    with pytest.raises(main_mod.ConfigError, match=message):
        main_mod.load_config(write_config(tmp_path, CONFIG.replace(old, new)))


def test_missing_thresholds_is_rejected(tmp_path):
    text = "\n".join(line for line in CONFIG.splitlines() if not line.startswith("thresholds"))
    with pytest.raises(main_mod.ConfigError, match="thresholds"):
        main_mod.load_config(write_config(tmp_path, text))
