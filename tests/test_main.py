import copy
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import requests

from slt_alert import main as main_mod
from slt_alert import slt, telegram
from tests.test_messages import REAL_ADDONS, REAL_SETUP, REAL_SUMMARY, YOUTH, YOUTH_LINE

ADDON = f"addon:{YOUTH}"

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


# --- the hourly run (Phase 3a, plan 8.1, D20) ------------------------------------

REAL = json.loads((Path(__file__).parent / "fixtures" / "usage_real.json").read_text())
TZ = ZoneInfo("Asia/Colombo")
NOW = datetime(2026, 12, 6, 7, 5, tzinfo=TZ)
CONFIG = """\
timezone: Asia/Colombo
thresholds: {main: [50, 75, 90, 100], addons: [75, 100], extra_gb_left: [10, 5, 2, 1, 0]}
summary: {after: "07:00"}
health: {alert_after_hours: 24}
buckets: [main, extra_gb, addons, bonus]
"""
FULL_ENV = {**SLT_ENV, "TELEGRAM_BOT_TOKEN": "111:bot-token-never-shown", "TELEGRAM_CHAT_ID": "4242"}


@pytest.fixture
def real_slt(monkeypatch):
    monkeypatch.setattr(slt, "login", lambda *a, **kw: "tok-abc")
    monkeypatch.setattr(slt, "get_usage", lambda *a, **kw: copy.deepcopy(REAL))
    monkeypatch.setattr(slt, "get_vas_bundles", lambda *a, **kw: copy.deepcopy(REAL_ADDONS))


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def send(session, token, chat_id, text, **kw):
        calls.append((token, chat_id, text))

    monkeypatch.setattr(telegram, "send", send)
    return calls


def run_now(args, environ, tmp_path, config=CONFIG, now=NOW):
    config_path = tmp_path / "config.yaml"
    if config is not None:
        config_path.write_text(config)
    return main_mod.main(args, env_path=tmp_path / ".env", environ=environ,
                         config_path=config_path, now=now, state_path=tmp_path / "state.json")


def state_file(tmp_path):
    return tmp_path / "state.json"


def baselined(tmp_path, **changes):
    """Write the state a first run leaves for the real fixture on 6 Dec (summary already sent)."""
    state = {"cycle": "31-Dec", "pending_cycle": None,
             "levels": {"main": 0, "extra_gb": 1, ADDON: 0},
             "main_used": 11.9, "last_summary": "2026-12-06"}
    state.update(changes)
    state_file(tmp_path).write_text(json.dumps(state))
    return state


def saved(tmp_path):
    return json.loads(state_file(tmp_path).read_text())


def test_first_run_sends_setup_and_saves_state(real_slt, sent, tmp_path, capsys):
    assert run_now([], FULL_ENV, tmp_path) == 0
    assert [text for _, _, text in sent] == [REAL_SETUP]
    assert sent[0][:2] == ("111:bot-token-never-shown", "4242")
    out = capsys.readouterr()
    assert out.out.strip() == "Sent 1 message(s)."
    assert saved(tmp_path)["levels"] == {"main": 0, "extra_gb": 1, ADDON: 0}
    assert saved(tmp_path)["last_summary"] == "2026-12-06"
    assert "bot-token-never-shown" not in out.out + out.err
    assert_no_secrets(out)


def test_second_run_sends_nothing_and_only_updates_last_ok(real_slt, sent, tmp_path, capsys):
    assert run_now([], FULL_ENV, tmp_path) == 0
    before = json.loads(state_file(tmp_path).read_text())
    capsys.readouterr()
    later = NOW.replace(hour=8)
    assert run_now([], FULL_ENV, tmp_path, now=later) == 0
    assert capsys.readouterr().out.strip() == "Nothing to send."
    assert len(sent) == 1
    after = json.loads(state_file(tmp_path).read_text())
    assert after == {**before, "last_ok": later.isoformat()}   # Phase 4 D3


def test_alerts_then_summary_in_order(real_slt, sent, tmp_path, capsys):
    baselined(tmp_path, levels={}, last_summary="2026-12-05")
    assert run_now([], FULL_ENV, tmp_path) == 0
    heads = [text.splitlines()[0] for _, _, text in sent]
    assert heads == ["🟡 Extra GB: 6.3 GB left (below 10 GB)", "📊 SLT data · Sun 6 Dec"]
    assert capsys.readouterr().out.strip() == "Sent 2 message(s)."
    assert saved(tmp_path)["levels"]["extra_gb"] == 1
    assert saved(tmp_path)["last_summary"] == "2026-12-06"


def test_telegram_failure_keeps_delivered_steps_and_resumes(real_slt, monkeypatch, tmp_path, capsys):
    # Three steps: Main 50% (from a lowered main_used state), Extra GB below 10, summary.
    baselined(tmp_path, levels={}, last_summary="2026-12-05")
    monkeypatch.setattr(slt, "get_usage", lambda *a, **kw: with_main_used(20.4))
    delivered = []

    def flaky(session, token, chat_id, text, **kw):
        if len(delivered) == 1:
            raise telegram.TelegramError("Telegram send failed: HTTP 502 Bad Gateway")
        delivered.append(text)

    monkeypatch.setattr(telegram, "send", flaky)
    assert run_now([], FULL_ENV, tmp_path) == 1
    out = capsys.readouterr()
    assert out.err.strip() == "Telegram send failed: HTTP 502 Bad Gateway"
    assert "bot-token-never-shown" not in out.out + out.err
    assert [t.splitlines()[0] for t in delivered] == ["🟡 Main passed 50% used"]
    assert saved(tmp_path)["levels"]["main"] == 1
    assert saved(tmp_path)["levels"]["extra_gb"] == 0       # not yet told
    assert saved(tmp_path)["last_summary"] == "2026-12-05"

    monkeypatch.setattr(telegram, "send", lambda s, t, c, text, **kw: delivered.append(text))
    assert run_now([], FULL_ENV, tmp_path) == 0
    assert [t.splitlines()[0] for t in delivered] == [
        "🟡 Main passed 50% used", "🟡 Extra GB: 6.3 GB left (below 10 GB)", "📊 SLT data · Sun 6 Dec"]
    assert capsys.readouterr().out.strip() == "Sent 2 message(s)."


def with_main_used(used):
    data = copy.deepcopy(REAL)
    for line in data["dataBundle"]["my_package_info"]["usageDetails"]:
        if line["name"] == "Standard":
            line["used"] = str(used)
    return data


def test_dry_run_prints_steps_and_never_sends_or_saves(real_slt, sent, tmp_path, capsys):
    baselined(tmp_path, levels={}, last_summary="2026-12-05")
    before = state_file(tmp_path).read_text()
    assert run_now(["--dry-run"], SLT_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert out.out == "\n---\n".join([
        "🟡 Extra GB: 6.3 GB left (below 10 GB)\nMain still has 28.1 GB left.", REAL_SUMMARY]) + "\n"
    assert sent == []
    assert state_file(tmp_path).read_text() == before
    assert_no_secrets(out)


def test_dry_run_first_run_shows_setup_without_writing_state(real_slt, sent, tmp_path, capsys):
    assert run_now(["--dry-run"], FULL_ENV, tmp_path) == 0
    assert capsys.readouterr().out == REAL_SETUP + "\n"
    assert sent == []
    assert not state_file(tmp_path).exists()


def test_dry_run_with_nothing_due(real_slt, tmp_path, capsys):
    baselined(tmp_path)
    assert run_now(["--dry-run"], SLT_ENV, tmp_path) == 0
    assert capsys.readouterr().out.strip() == "Nothing to send."


def test_now_at_three_sends_the_summary(real_slt, sent, tmp_path, capsys):
    baselined(tmp_path)
    assert run_now(["--now"], FULL_ENV, tmp_path, now=NOW.replace(hour=3)) == 0
    assert sent == [("111:bot-token-never-shown", "4242", REAL_SUMMARY)]
    assert capsys.readouterr().out.strip() == "Sent 1 message(s)."


def test_now_dry_run_prints_summary_with_slt_vars_only(real_slt, tmp_path, capsys):
    baselined(tmp_path)
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert out.out == REAL_SUMMARY + "\n"
    assert out.err == ""
    assert_no_secrets(out)


def test_now_dry_run_follows_config_bucket_order(real_slt, tmp_path, capsys):
    baselined(tmp_path)
    config = CONFIG.replace("[main, extra_gb, addons, bonus]", "[addons, main]")
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path, config) == 0
    assert capsys.readouterr().out.splitlines()[3:5] == [
        YOUTH_LINE,
        "🟢 Main: 28.1 of 40 GB left (29% used)",
    ]


def test_needs_telegram_vars_but_dry_run_does_not(real_slt, sent, tmp_path, capsys):
    assert run_now(["--now"], SLT_ENV, tmp_path) == 1
    assert "TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID" in capsys.readouterr().err
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path) == 0
    assert sent == []


def test_missing_config_fails(real_slt, tmp_path, capsys):
    assert run_now(["--dry-run"], SLT_ENV, tmp_path, config=None) == 1
    out = capsys.readouterr()
    assert out.err.startswith("Config error: ")
    assert out.out == ""


def reject_login(monkeypatch):
    def login(*a, **kw):
        raise slt.SltError("Login rejected (HTTP 401)", kind="login")

    monkeypatch.setattr(slt, "login", login)


def test_read_failure_exits_0_and_records_it(monkeypatch, sent, tmp_path, capsys):
    """Phase 4 D1, D6: a failed read is green; the first failure sends nothing."""
    before = baselined(tmp_path)
    reject_login(monkeypatch)
    assert run_now([], FULL_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert out.err.strip() == "Read failed: Login rejected (HTTP 401)"
    assert out.out.strip() == "Nothing to send."
    assert sent == []
    assert saved(tmp_path) == {**before, "read_failure": {"since": NOW.isoformat(), "warned": None}}
    assert_no_secrets(out)


def test_read_failure_sends_the_health_alert_when_due(monkeypatch, sent, tmp_path, capsys):
    baselined(tmp_path, last_ok="2026-12-05T05:05:00+05:30",
              read_failure={"since": "2026-12-05T06:05:00+05:30", "warned": None})
    reject_login(monkeypatch)
    assert run_now([], FULL_ENV, tmp_path) == 0
    (text,) = [t for _, _, t in sent]
    assert text == ("⚠️ Can't read SLT usage\n"
                    "No successful read for 26 h (last: Sat 5 Dec, 05:05).\n"
                    "Last error: login rejected.\n"
                    "Checks continue every hour.")
    assert capsys.readouterr().out.strip() == "Sent 1 message(s)."
    assert saved(tmp_path)["read_failure"]["warned"] == NOW.isoformat()


def test_read_failure_dry_run_writes_nothing(monkeypatch, sent, tmp_path, capsys):
    reject_login(monkeypatch)
    assert run_now(["--dry-run"], SLT_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert out.err.strip() == "Read failed: Login rejected (HTTP 401)"
    assert out.out.strip() == "Nothing to send."
    assert not state_file(tmp_path).exists()


def test_unavailable_read_exits_0(monkeypatch, sent, tmp_path, capsys):
    def login(*a, **kw):
        raise slt.SltUnavailable("Login: MySLT unavailable after 3 attempts (Timeout)", kind="timeout")

    monkeypatch.setattr(slt, "login", login)
    assert run_now([], FULL_ENV, tmp_path) == 0
    assert "Read failed: Login: MySLT unavailable" in capsys.readouterr().err


def test_corrupt_state_warns_then_baselines(real_slt, sent, tmp_path, capsys):
    state_file(tmp_path).write_text("{not json")
    assert run_now([], FULL_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert "Warning: state.json unreadable, starting fresh" in out.err
    assert [text for _, _, text in sent] == [REAL_SETUP]


@pytest.mark.parametrize("flag", ["--now", "--dry-run"])
def test_dump_cannot_be_combined(flag, fake_slt, tmp_path):
    with pytest.raises(SystemExit) as exc:
        run(["--dump", flag], SLT_ENV, tmp_path)
    assert exc.value.code == 2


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


# --- add-ons list (Phase 3b D1) -------------------------------------------------------

def test_plain_run_reads_the_add_ons_list_after_usage(monkeypatch, sent, tmp_path, capsys):
    calls = []
    monkeypatch.setattr(slt, "login", lambda *a, **kw: calls.append("login") or "tok-abc")

    def get_usage(session, client_id, token, subscriber_id, **kw):
        calls.append(("usage", client_id, token, subscriber_id))
        return copy.deepcopy(REAL)

    def get_vas_bundles(session, client_id, token, subscriber_id, **kw):
        calls.append(("addons", client_id, token, subscriber_id))
        return copy.deepcopy(REAL_ADDONS)

    monkeypatch.setattr(slt, "get_usage", get_usage)
    monkeypatch.setattr(slt, "get_vas_bundles", get_vas_bundles)
    baselined(tmp_path)
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path) == 0
    assert calls == ["login", ("usage", "client-123", "tok-abc", "94112345678"),
                     ("addons", "client-123", "tok-abc", "94112345678")]
    assert YOUTH_LINE in capsys.readouterr().out.splitlines()


# --- add-ons list fails (Phase 3b D6) ----------------------------------------------------

def test_add_ons_failure_keeps_the_run_going(real_slt, monkeypatch, sent, tmp_path, capsys):
    def broken(*a, **kw):
        raise slt.SltUnavailable("Add-ons read: MySLT unavailable after 3 attempts (gateway error, HTTP 500)")

    monkeypatch.setattr(slt, "get_vas_bundles", broken)
    baselined(tmp_path, levels={"main": 0, "extra_gb": 0, ADDON: 1}, last_summary="2026-12-05")
    assert run_now([], FULL_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert out.err.strip() == ("Add-ons read failed: Add-ons read: MySLT unavailable after 3 attempts "
                               "(gateway error, HTTP 500)")
    heads = [text.splitlines()[0] for _, _, text in sent]
    assert heads == ["🟡 Extra GB: 6.3 GB left (below 10 GB)", "📊 SLT data · Sun 6 Dec"]
    assert "🟡 Add-ons: 6.6 of 20 GB left (67% used) · details not available" in sent[-1][2].splitlines()
    state = saved(tmp_path)
    assert state["levels"][ADDON] == 1
    assert state["addons_failure"]["warned"] is None
    assert_no_secrets(out)


def test_unreadable_add_ons_reply_counts_as_a_failure(real_slt, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(slt, "get_vas_bundles", lambda *a, **kw: {"isSuccess": True})
    baselined(tmp_path)
    assert run_now(["--now", "--dry-run"], SLT_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert out.err.strip() == "Add-ons read failed: Add-ons response has no dataBundle"
    assert "details not available" in out.out


def test_login_failure_skips_the_add_ons_read(monkeypatch, sent, tmp_path, capsys):
    def never(*a, **kw):
        raise AssertionError("add-ons must not be read without a login")

    reject_login(monkeypatch)
    monkeypatch.setattr(slt, "get_vas_bundles", never)
    assert run_now([], FULL_ENV, tmp_path) == 0
    assert capsys.readouterr().err.strip() == "Read failed: Login rejected (HTTP 401)"

# --- ping, /log and run report (Phase 4 D7, D8, D11) --------------------------------

HC_URL = "https://hc-ping.com/0000-secret-uuid"
HC_ENV = {**FULL_ENV, "HEALTHCHECK_URL": HC_URL}


class PingSession:
    def __init__(self, outcome=None):
        self.calls, self.outcome = [], outcome

    def _call(self, method, url, **kw):
        self.calls.append((method, url, kw))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome or FakeHttp(200)

    def get(self, url, **kw):
        return self._call("GET", url, **kw)

    def post(self, url, **kw):
        return self._call("POST", url, **kw)


class FakeHttp:
    def __init__(self, status_code):
        self.status_code = status_code


@pytest.fixture
def pings(monkeypatch, sent):
    """Records pings and Telegram sends in one ordered list of events."""
    events = []

    def ping(session, url, path="", body=None):
        events.append(("ping", url + path, body))

    def send(session, token, chat_id, text, **kw):
        sent.append((token, chat_id, text))
        events.append(("send", text.splitlines()[0]))

    monkeypatch.setattr(main_mod, "ping", ping)
    monkeypatch.setattr(telegram, "send", send)
    return events


def test_good_run_pings_after_the_read_and_before_telegram(real_slt, pings, tmp_path):
    assert run_now([], HC_ENV, tmp_path) == 0
    assert pings[0] == ("ping", HC_URL, None)
    assert pings[1][0] == "send"


def test_failed_read_posts_the_reason_to_log(monkeypatch, pings, tmp_path):
    baselined(tmp_path)
    reject_login(monkeypatch)
    assert run_now([], HC_ENV, tmp_path) == 0
    assert pings == [("ping", HC_URL + "/log", "Read failed: login rejected")]


@pytest.mark.parametrize("args, env", [([], FULL_ENV), (["--dry-run"], HC_ENV)])
def test_no_ping_without_url_or_on_dry_run(args, env, real_slt, pings, tmp_path):
    assert run_now(args, env, tmp_path) == 0
    assert [e for e in pings if e[0] == "ping"] == []


def test_dump_never_pings(fake_slt, pings, tmp_path):
    assert run(["--dump"], {**SLT_ENV, "HEALTHCHECK_URL": HC_URL}, tmp_path) == 0
    assert pings == []


def test_ping_get_and_post_shapes(capsys):
    session = PingSession()
    main_mod.ping(session, HC_URL)
    main_mod.ping(session, HC_URL, "/log", "Read failed: timeout")
    assert session.calls == [
        ("GET", HC_URL, {"timeout": 10}),
        ("POST", HC_URL + "/log", {"timeout": 10, "data": b"Read failed: timeout"}),
    ]
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("outcome, shown", [
    (requests.ConnectionError(f"cannot reach {HC_URL}"), "Ping failed: ConnectionError"),
    (FakeHttp(404), "Ping failed: HTTP 404"),
])
def test_ping_failure_is_printed_without_the_url(outcome, shown, capsys):
    main_mod.ping(PingSession(outcome), HC_URL)       # never raises
    err = capsys.readouterr().err
    assert err.strip() == shown
    assert "secret-uuid" not in err


def test_ping_failure_does_not_change_the_exit_code(real_slt, sent, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(main_mod.requests, "Session", lambda: PingSession(requests.Timeout("slow")))
    assert run_now([], HC_ENV, tmp_path) == 0
    out = capsys.readouterr()
    assert "Ping failed: Timeout" in out.err
    assert "secret-uuid" not in out.out + out.err


def test_run_report_is_appended_to_the_step_summary(real_slt, pings, tmp_path):
    report = tmp_path / "summary.md"
    report.write_text("earlier\n")
    baselined(tmp_path)
    assert run_now([], {**FULL_ENV, "GITHUB_STEP_SUMMARY": str(report)}, tmp_path) == 0
    assert report.read_text() == ("earlier\nMain 29% used · Extra GB 6.3 GB left · "
                                  f"{YOUTH} 67% used · sent 0 messages\n")


def test_run_report_after_a_failed_read(monkeypatch, pings, tmp_path):
    report = tmp_path / "summary.md"
    baselined(tmp_path)
    reject_login(monkeypatch)
    assert run_now([], {**FULL_ENV, "GITHUB_STEP_SUMMARY": str(report)}, tmp_path) == 0
    assert report.read_text() == "Read failed: login rejected · sent 0 messages\n"


def test_no_run_report_without_step_summary(real_slt, pings, tmp_path):
    assert run_now([], FULL_ENV, tmp_path) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["config.yaml", "state.json"]
