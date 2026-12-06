import pytest
import requests

from slt_alert import telegram
from tests.test_slt import FakeResponse, FakeSession, Sleeps

TOKEN = "123456789:AAsecret-token-never-shown"
CHAT_ID = "987654321"
URL = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
OK = FakeResponse(200, {"ok": True, "result": {"message_id": 1}})


def send(session, sleep=None, text="hello"):
    return telegram.send(session, TOKEN, CHAT_ID, text, sleep=Sleeps() if sleep is None else sleep)


def assert_clean(exc):
    assert TOKEN not in str(exc)
    assert "AAsecret" not in str(exc)
    assert exc.__cause__ is None
    assert exc.__suppress_context__


def test_success_request_shape():
    session = FakeSession(OK)
    send(session, text="📊 SLT data\n🟢 Main")
    (call,) = session.calls
    assert call["method"] == "POST"
    assert call["url"] == URL
    assert call["json"] == {"chat_id": CHAT_ID, "text": "📊 SLT data\n🟢 Main"}
    assert "parse_mode" not in call["json"]
    assert call["timeout"] == 20


def test_5xx_twice_then_success_is_retried():
    sleeps = Sleeps()
    session = FakeSession(FakeResponse(502, None, "Bad Gateway"), FakeResponse(500, None), OK)
    send(session, sleeps)
    assert len(session.calls) == 3
    assert sleeps == [2, 4]


@pytest.mark.parametrize("error", [requests.Timeout("read timed out"),
                                   requests.ConnectionError("connection reset")])
def test_timeout_and_connection_errors_are_retried(error):
    sleeps = Sleeps()
    session = FakeSession(error, OK)
    send(session, sleeps)
    assert len(session.calls) == 2
    assert sleeps == [2]


def test_three_failures_raise_after_three_calls():
    sleeps = Sleeps()
    session = FakeSession(FakeResponse(503), requests.Timeout("t"), FakeResponse(502))
    with pytest.raises(telegram.TelegramError) as exc:
        send(session, sleeps)
    assert len(session.calls) == 3
    assert sleeps == [2, 4]
    assert str(exc.value).startswith("Telegram send failed: ")
    assert_clean(exc.value)


@pytest.mark.parametrize("status, description", [
    (401, "Unauthorized"),
    (400, "Bad Request: chat not found"),
    (429, "Too Many Requests: retry after 5"),
])
def test_4xx_is_not_retried_and_names_telegram_reason(status, description):
    sleeps = Sleeps()
    session = FakeSession(FakeResponse(status, {"ok": False, "error_code": status,
                                                "description": description}))
    with pytest.raises(telegram.TelegramError) as exc:
        send(session, sleeps)
    assert len(session.calls) == 1
    assert sleeps == []
    assert str(exc.value) == f"Telegram send failed: HTTP {status} {description}"
    assert_clean(exc.value)


def test_4xx_without_json_body():
    session = FakeSession(FakeResponse(404, None, "<html>Not Found</html>"))
    with pytest.raises(telegram.TelegramError) as exc:
        send(session)
    assert str(exc.value) == "Telegram send failed: HTTP 404"


def test_ok_false_on_200_is_an_error():
    session = FakeSession(FakeResponse(200, {"ok": False, "description": "Bad Request: message is empty"}))
    with pytest.raises(telegram.TelegramError) as exc:
        send(session)
    assert len(session.calls) == 1
    assert "message is empty" in str(exc.value)


def test_non_json_200_is_an_error():
    session = FakeSession(FakeResponse(200, None, "<html>"))
    with pytest.raises(telegram.TelegramError):
        send(session)
    assert len(session.calls) == 1


def test_token_is_scrubbed_from_request_exception_text():
    # requests puts the full URL, token included, into its exception messages.
    error = requests.ConnectionError(
        f"HTTPSConnectionPool(host='api.telegram.org', port=443): Max retries exceeded with url: "
        f"/bot{TOKEN}/sendMessage (Caused by NameResolutionError)")
    session = FakeSession(error, error, error)
    with pytest.raises(telegram.TelegramError) as exc:
        send(session)
    assert "/bot***/sendMessage" in str(exc.value)
    assert_clean(exc.value)


def test_token_echoed_in_description_is_scrubbed():
    session = FakeSession(FakeResponse(400, {"ok": False, "description": f"bad bot {TOKEN}"}))
    with pytest.raises(telegram.TelegramError) as exc:
        send(session)
    assert_clean(exc.value)
