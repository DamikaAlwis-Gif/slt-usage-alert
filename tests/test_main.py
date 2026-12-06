import json

import pytest

from slt_alert import main as main_mod
from slt_alert import slt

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
