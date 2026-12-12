import pytest
import requests

from slt_alert import slt

USER = "someone@example.com"
PASSWORD = "pa55-word-never-shown"
CLIENT_ID = "client-123"
SUBSCRIBER = "94112345678"

GATEWAY_500 = {"httpCode": "500", "httpMessage": "URL Open error",
               "moreInformation": "Could not connect to endpoint"}


class FakeResponse:
    def __init__(self, status_code=200, body=None, text=None):
        self.status_code = status_code
        self._body = body
        self.text = text if text is not None else ("" if body is None else repr(body))

    def json(self):
        if self._body is None:
            raise ValueError("not JSON")
        return self._body


class FakeSession:
    """Returns (or raises) queued outcomes in order and records every call."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append({"method": method, "url": url, **kwargs})
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class Sleeps(list):
    def __call__(self, seconds):
        self.append(seconds)


def ok_login(token="tok-abc"):
    return FakeResponse(200, {"accessToken": token, "refreshToken": "r", "user_id": None, "name": None})


def do_login(session, sleep=None):
    return slt.login(session, CLIENT_ID, USER, PASSWORD, sleep=Sleeps() if sleep is None else sleep)


# --- login ----------------------------------------------------------------

def test_login_success_request_shape():
    session = FakeSession(ok_login())
    assert do_login(session) == "tok-abc"
    (call,) = session.calls
    assert call["method"] == "POST"
    assert call["url"] == "https://omniscapp.slt.lk/slt/ext/api/Account/Login"
    assert call["data"] == {"username": USER, "password": PASSWORD, "channelID": "WEB"}
    assert call["headers"]["X-IBM-Client-Id"] == CLIENT_ID
    assert call["timeout"] == 20


def test_login_retries_gateway_envelope_then_succeeds():
    sleeps = Sleeps()
    session = FakeSession(FakeResponse(200, GATEWAY_500), FakeResponse(500, GATEWAY_500), ok_login())
    assert do_login(session, sleeps) == "tok-abc"
    assert len(session.calls) == 3
    assert sleeps == [2, 4]


@pytest.mark.parametrize("failure", [
    FakeResponse(503, text="Service Unavailable"),
    requests.Timeout("slow"),
    requests.ConnectionError("down"),
])
def test_login_retries_5xx_timeout_and_connection_error(failure):
    sleeps = Sleeps()
    session = FakeSession(failure, ok_login())
    assert do_login(session, sleeps) == "tok-abc"
    assert sleeps == [2]


def test_login_gives_up_after_three_attempts():
    sleeps = Sleeps()
    session = FakeSession(*[FakeResponse(200, GATEWAY_500)] * 3)
    with pytest.raises(slt.SltUnavailable):
        do_login(session, sleeps)
    assert len(session.calls) == 3
    assert sleeps == [2, 4]


@pytest.mark.parametrize("status", [400, 401])
def test_login_4xx_is_rejected_without_retry(status):
    sleeps = Sleeps()
    session = FakeSession(FakeResponse(status, {"errorMessage": "Invalid credentials"}))
    with pytest.raises(slt.SltError) as err:
        do_login(session, sleeps)
    assert not isinstance(err.value, slt.SltUnavailable)
    assert len(session.calls) == 1
    assert sleeps == []
    assert "Invalid credentials" in str(err.value)
    assert err.value.response == {"http_status": status, "body": {"errorMessage": "Invalid credentials"}}


@pytest.mark.parametrize("body", [
    {"refreshToken": "r"},
    {"accessToken": None},
    {"accessToken": ""},
])
def test_login_without_token_is_rejected(body):
    session = FakeSession(FakeResponse(200, body))
    with pytest.raises(slt.SltError) as err:
        do_login(session)
    assert not isinstance(err.value, slt.SltUnavailable)
    assert len(session.calls) == 1


@pytest.mark.parametrize("key", ["errorMessege", "errorMessage", "message"])
def test_login_error_includes_slt_reason(key):
    session = FakeSession(FakeResponse(200, {"accessToken": None, key: "Account locked"}))
    with pytest.raises(slt.SltError, match="Account locked"):
        do_login(session)


def test_login_error_never_contains_credentials():
    reason = f"Invalid password {PASSWORD} for {USER}"
    session = FakeSession(FakeResponse(401, {"errorMessage": reason}))
    with pytest.raises(slt.SltError) as err:
        do_login(session)
    assert PASSWORD not in str(err.value)
    assert USER not in str(err.value)


def test_login_non_json_rejection_keeps_short_text():
    session = FakeSession(FakeResponse(403, text="<html>" + "x" * 500))
    with pytest.raises(slt.SltError) as err:
        do_login(session)
    assert err.value.response["http_status"] == 403
    assert len(err.value.response["body"]) == 200


# --- get_usage ------------------------------------------------------------

USAGE_OK = {"isSuccess": True, "errorMessege": None, "dataBundle": {"status": "NORMAL"}}


def do_usage(session, sleep=None):
    return slt.get_usage(session, CLIENT_ID, "tok-abc", SUBSCRIBER,
                         sleep=Sleeps() if sleep is None else sleep)


def test_usage_success_request_shape():
    session = FakeSession(FakeResponse(200, USAGE_OK))
    assert do_usage(session) == USAGE_OK
    (call,) = session.calls
    assert call["method"] == "GET"
    assert call["url"] == "https://omniscapp.slt.lk/slt/ext/api/BBVAS/UsageSummary"
    assert call["params"] == {"subscriberID": SUBSCRIBER}
    assert call["headers"]["Authorization"] == "Bearer tok-abc"
    assert call["headers"]["X-IBM-Client-Id"] == CLIENT_ID
    assert call["timeout"] == 20


def test_usage_retries_gateway_envelope():
    sleeps = Sleeps()
    session = FakeSession(FakeResponse(200, GATEWAY_500), FakeResponse(200, USAGE_OK))
    assert do_usage(session, sleeps) == USAGE_OK
    assert sleeps == [2]


def test_usage_gives_up_after_three_attempts():
    session = FakeSession(*[requests.Timeout("slow")] * 3)
    with pytest.raises(slt.SltUnavailable):
        do_usage(session)
    assert len(session.calls) == 3


def test_usage_not_success_raises_with_reason_without_retry():
    body = {"isSuccess": False, "errorMessege": "Invalid subscriber", "dataBundle": None}
    session = FakeSession(FakeResponse(200, body))
    with pytest.raises(slt.SltError, match="Invalid subscriber") as err:
        do_usage(session)
    assert not isinstance(err.value, slt.SltUnavailable)
    assert len(session.calls) == 1
    assert err.value.response == {"http_status": 200, "body": body}


@pytest.mark.parametrize("body", [{"dataBundle": {}}, {"isSuccess": "true"}, {"isSuccess": None}, ["x"]])
def test_usage_success_flag_must_be_exactly_true(body):
    session = FakeSession(FakeResponse(200, body))
    with pytest.raises(slt.SltError):
        do_usage(session)


def test_usage_non_json_body_raises():
    session = FakeSession(FakeResponse(200, text="<html>maintenance</html>"))
    with pytest.raises(slt.SltError, match="not JSON"):
        do_usage(session)


def test_usage_expired_token_401_raises():
    session = FakeSession(FakeResponse(401, {"httpCode": "401", "httpMessage": "Unauthorized"}))
    with pytest.raises(slt.SltError, match="HTTP 401"):
        do_usage(session)


# --- add-ons and Extra GB replies (Phase 3a, plan 2.1) ----------------------

OTHER_READS = [
    (slt.get_vas_bundles, "/BBVAS/GetDashboardVASBundles", "Add-ons read"),
    (slt.get_extra_gb, "/BBVAS/ExtraGB", "Extra GB read"),
]


@pytest.mark.parametrize("fetch, path, what", OTHER_READS)
def test_other_reads_request_shape(fetch, path, what):
    body = {"isSuccess": True, "dataBundle": {"usageDetails": []}}
    session = FakeSession(FakeResponse(200, body))
    assert fetch(session, CLIENT_ID, "tok-abc", SUBSCRIBER, sleep=Sleeps()) == body
    (call,) = session.calls
    assert call["method"] == "GET"
    assert call["url"] == "https://omniscapp.slt.lk/slt/ext/api" + path
    assert call["params"] == {"subscriberID": SUBSCRIBER}
    assert call["headers"]["Authorization"] == "Bearer tok-abc"
    assert call["headers"]["X-IBM-Client-Id"] == CLIENT_ID


@pytest.mark.parametrize("fetch, path, what", OTHER_READS)
def test_other_reads_retry_and_check_is_success(fetch, path, what):
    sleeps = Sleeps()
    ok = {"isSuccess": True, "dataBundle": None}
    session = FakeSession(FakeResponse(200, GATEWAY_500), FakeResponse(200, ok))
    assert fetch(session, CLIENT_ID, "tok-abc", SUBSCRIBER, sleep=sleeps) == ok
    assert sleeps == [2]
    bad = FakeSession(FakeResponse(200, {"isSuccess": False, "errorMessege": "nope"}))
    with pytest.raises(slt.SltError, match=f"{what} failed .*nope"):
        fetch(bad, CLIENT_ID, "tok-abc", SUBSCRIBER, sleep=Sleeps())


def test_mask_hides_subscriptionid_and_keeps_addon_fields():
    data = {"isSuccess": True, "dataBundle": {"usageDetails": [
        {"name": "Youth Add-on (7 days)", "limit": "20.0", "used": "2.1",
         "expiry_date": "18-Dec", "subscriptionid": "2070010184"}]}}
    line = slt.mask(data, SECRETS)["dataBundle"]["usageDetails"][0]
    assert line == {"name": "Youth Add-on (7 days)", "limit": "20.0", "used": "2.1",
                    "expiry_date": "18-Dec", "subscriptionid": "***"}


# --- mask -----------------------------------------------------------------

SECRETS = [USER, PASSWORD, SUBSCRIBER]


def sample_usage():
    return {
        "isSuccess": True,
        "errorMessege": None,
        "subscriberID": SUBSCRIBER,
        "dataBundle": {
            "status": "NORMAL",
            "note": "Usage for 0112345678",
            "contact": f"Mailed to {USER}",
            "other_line": "Linked 94770000000",
            "my_package_summary": {"limit": "100.0", "used": "25.0", "volume_unit": "GB"},
            "my_package_info": {
                "package_name": "Web Family Xtra",
                "usageDetails": [{"name": "Any Time Usage.", "limit": "100.0", "percentage": 75,
                                  "expiry_date": "31-Dec"}],
            },
        },
    }


def test_mask_hides_identifiers_and_keeps_the_rest():
    masked = slt.mask(sample_usage(), SECRETS)
    bundle = masked["dataBundle"]
    assert masked["subscriberID"] == "***"
    assert bundle["note"] == "***"           # local 0… form of the subscriber id
    assert bundle["contact"] == "***"        # username
    assert bundle["other_line"] == "***"     # any 94\d{9}
    assert bundle["my_package_info"]["package_name"] == "Web Family Xtra"
    assert bundle["my_package_info"]["usageDetails"][0]["name"] == "Any Time Usage."
    assert bundle["my_package_info"]["usageDetails"][0]["percentage"] == 75
    assert bundle["my_package_summary"] == {"limit": "100.0", "used": "25.0", "volume_unit": "GB"}
    assert masked["isSuccess"] is True and masked["errorMessege"] is None


def test_mask_login_response_keys():
    body = {"accessToken": "eyJabc", "refreshToken": "eyJdef", "user_id": "u-1", "name": "A Person",
            "note": f"bad {PASSWORD}"}
    assert slt.mask(body, SECRETS) == {"accessToken": "***", "refreshToken": "***", "user_id": "***",
                                       "name": "***", "note": "***"}


def test_mask_keeps_nulls_and_does_not_modify_input():
    data = {"accessToken": None, "name": None, "items": [{"name": "Night Time Usage"}]}
    original = sample_usage()
    slt.mask(original, SECRETS)
    assert original == sample_usage()
    assert slt.mask(data, SECRETS) == data


# --- failure kinds (Phase 4 D4) --------------------------------------------

def test_rejected_login_kind_is_login():
    with pytest.raises(slt.SltError) as err:
        do_login(FakeSession(FakeResponse(401, text="")))
    assert err.value.kind == "login"


@pytest.mark.parametrize("failure, kind", [
    (FakeResponse(500, GATEWAY_500), "gateway"),
    (FakeResponse(200, GATEWAY_500), "gateway"),
    (requests.ConnectionError("down"), "gateway"),
    (requests.Timeout("slow"), "timeout"),
])
def test_unavailable_after_retries_kind(failure, kind):
    with pytest.raises(slt.SltUnavailable) as err:
        do_login(FakeSession(failure, failure, failure))
    assert err.value.kind == kind


@pytest.mark.parametrize("response", [
    FakeResponse(200, text="<html>"),
    FakeResponse(200, {"isSuccess": False, "errorMessege": "nope"}),
])
def test_bad_usage_reply_kind_is_unexpected(response):
    with pytest.raises(slt.SltError) as err:
        do_usage(FakeSession(response))
    assert err.value.kind == "unexpected"


def test_parse_error_kind_is_unexpected():
    with pytest.raises(slt.SltError) as err:
        slt.parse({"isSuccess": True, "dataBundle": None}, None)
    assert err.value.kind == "unexpected"
