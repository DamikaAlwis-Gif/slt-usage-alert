import json
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

import pytest

from slt_alert import messages, rules, slt
from slt_alert.slt import Bucket, Usage

REAL = json.loads((Path(__file__).parent / "fixtures" / "usage_real.json").read_text())
DUMP_DAY = date(2026, 12, 6)
YOUTH = "Youth Add-on (7 days)"
# The add-ons reply matching usage_real.json on 6 Dec (vas_data_summary 13.4 of 20 used).
REAL_ADDONS = {"isSuccess": True, "dataBundle": {"usageDetails": [
    {"name": YOUTH, "limit": "20.0", "used": "13.4", "volume_unit": "GB", "expiry_date": "12-Dec"}]}}
YOUTH_LINE = f"🟡 {YOUTH}: 6.6 of 20 GB left (67% used) · renews in 6 days (12 Dec)"
TZ = ZoneInfo("Asia/Colombo")
CONFIG = {
    "timezone": "Asia/Colombo",
    "thresholds": {"main": [50, 75, 90, 100], "addons": [75, 100], "extra_gb_left": [10, 5, 2, 1, 0]},
    "summary": {"after": "07:00"},
    "health": {"alert_after_hours": 24},
    "buckets": ["main", "extra_gb", "addons", "bonus"],
}

# The summary example in specs/message-formats.md §1.
REAL_SUMMARY = """\
📊 SLT data · Sun 6 Dec
Cycle ends 31 Dec (25 days)

🟢 Main: 28.1 of 40 GB left (29% used)
🟡 Extra GB: 6.3 GB left
🟡 Youth Add-on (7 days): 6.6 of 20 GB left (67% used) · renews in 6 days (12 Dec)

Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)
⚠️ At 2.0 GB/day, Main runs out around 20 Dec, 11 days before reset."""

# The set-up example in specs/message-formats.md §6.
REAL_SETUP = """\
✅ SLT usage alerts running
Tracking started (first run, or saved state was lost).
Summary every morning after 07:00. Main alerts at 50, 75, 90, 100% used.
Extra GB alerts at 10, 5, 2, 1, 0 GB left. Add-ons alerts at 75, 100% used.

Cycle ends 31 Dec (25 days)
🟢 Main: 28.1 of 40 GB left (29% used)
🟡 Extra GB: 6.3 GB left
🟡 Youth Add-on (7 days): 6.6 of 20 GB left (67% used) · renews in 6 days (12 Dec)

Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)
Already passed (no alerts): Extra GB below 10 GB."""


def real_usage():
    """usage_real.json with the matching add-ons list, as main.read_usage builds it."""
    return slt.with_addons(slt.parse(REAL, DUMP_DAY), slt.parse_addons(REAL_ADDONS, DUMP_DAY))


def with_order(order):
    return {**CONFIG, "buckets": order}


def b(limit, used, key="main", label="Main"):
    return Bucket(key, label, limit, used)


# --- emoji ------------------------------------------------------------------

@pytest.mark.parametrize("pct, expected", [
    (0, "🟢"), (49, "🟢"), (50, "🟡"), (74, "🟡"), (75, "🟠"), (89, "🟠"),
    (90, "🔴"), (99, "🔴"), (100, "⛔"),
])
def test_emoji_bands(pct, expected):
    assert messages.emoji(pct) == expected


# --- pct (D11) --------------------------------------------------------------

def test_pct_rounds_down():
    assert messages.pct(b(40, 11.9)) == 29          # 29.75


def test_pct_caps_at_100():
    assert messages.pct(b(10, 12)) == 100


def test_pct_absorbs_float_noise():
    assert messages.pct(b(100, 66.9999999999)) == 67


def test_pct_below_100_while_data_left():
    assert messages.pct(b(100, 99.96)) == 99


# --- GB formatting ----------------------------------------------------------

def test_gb_left_one_decimal():
    assert messages.gb_left(b(80, 73.7)) == "6.3"   # 6.299999…


def test_gb_left_tiny_remainder():
    assert messages.gb_left(b(10, 9.96)) == "<0.1"


def test_gb_left_used_up_and_over():
    assert messages.gb_left(b(1.7, 1.7)) == "0.0"
    assert messages.gb_left(b(10, 12)) == "0.0"


@pytest.mark.parametrize("limit, expected", [(40.0, "40"), (1.7, "1.7"), (2.5, "2.5"), (100, "100"),
                                             (0.25, "0.25")])
def test_gb_limit_drops_trailing_zeros(limit, expected):
    assert messages.gb_limit(limit) == expected


# --- days ---------------------------------------------------------------------

@pytest.mark.parametrize("end, expected", [
    (date(2026, 12, 31), "25 days"),
    (date(2026, 12, 7), "1 day"),
    (date(2026, 12, 6), "today"),
    (date(2026, 12, 1), "today"),   # already past (D11)
])
def test_days(end, expected):
    assert messages.days(end, DUMP_DAY) == expected


# --- lines ----------------------------------------------------------------------

def test_bucket_line():
    assert messages.bucket_line(b(100, 62.4)) == "🟡 Main: 37.6 of 100 GB left (62% used)"


def test_bucket_line_used_up():
    line = messages.bucket_line(b(10, 10, "addons", "Add-ons"))
    assert line == "⛔ Add-ons: 0.0 of 10 GB left (100% used)"


def test_cycle_line():
    assert messages.cycle_line(date(2026, 12, 31), DUMP_DAY) == "Cycle ends 31 Dec (25 days)"
    assert messages.cycle_line(None, DUMP_DAY) == "Cycle end date not reported"


# --- summary --------------------------------------------------------------------

def test_summary_of_real_account():
    usage = real_usage()
    fc = rules.forecast(usage, DUMP_DAY)
    assert messages.summary(usage, DUMP_DAY, CONFIG, fc=fc) == REAL_SUMMARY


def test_summary_without_forecast_ends_with_internet_left():
    usage = real_usage()
    assert messages.summary(usage, DUMP_DAY, CONFIG) == REAL_SUMMARY.rsplit("\n", 1)[0]


def test_summary_main_missing_still_shows_forecast_line():
    usage = Usage([extra(6.3)], "31-Dec", date(2026, 12, 31))
    text = messages.summary(usage, DUMP_DAY, CONFIG, fc=rules.forecast(usage, DUMP_DAY))
    assert text.splitlines()[3:] == ["Main: not reported this time", "🟡 Extra GB: 6.3 GB left", "",
                                     "📈 No forecast: Main quota not reported."]


def test_summary_without_buckets_has_no_forecast():
    usage = Usage([], "31-Dec", date(2026, 12, 31))
    text = messages.summary(usage, DUMP_DAY, CONFIG, fc=rules.forecast(usage, DUMP_DAY))
    assert text.splitlines()[3:] == ["No data buckets reported by MySLT."]


def test_summary_follows_order_and_leaves_out_unlisted():
    usage = real_usage()
    text = messages.summary(usage, DUMP_DAY, with_order(["addons", "main"]))
    assert text.splitlines()[3:5] == [
        YOUTH_LINE,
        "🟢 Main: 28.1 of 40 GB left (29% used)",
    ]


def test_summary_unknown_cycle_end():
    usage = Usage([b(40, 11.9)], None, None)
    assert messages.summary(usage, DUMP_DAY, CONFIG) == (
        "📊 SLT data · Sun 6 Dec\n"
        "Cycle end date not reported\n"
        "\n"
        "🟢 Main: 28.1 of 40 GB left (29% used)\n"
        "\n"
        "Internet left: 28.1 GB (Main)"
    )


def test_summary_without_buckets():
    usage = Usage([], "31-Dec", date(2026, 12, 31))
    assert messages.summary(usage, DUMP_DAY, CONFIG).splitlines()[3:] == [
        "No data buckets reported by MySLT."
    ]


# --- bucket block and Internet left (Phase 3a, D12) ---------------------------------

def extra(left):
    return Bucket("extra_gb", "Extra GB", 80.0, 80.0 - left)


@pytest.mark.parametrize("left, line", [
    (12.0, "🟢 Extra GB: 12.0 GB left"),
    (6.3, "🟡 Extra GB: 6.3 GB left"),
    (4.0, "🟠 Extra GB: 4.0 GB left"),
    (1.5, "🔴 Extra GB: 1.5 GB left"),
    (0.5, "🔴 Extra GB: 0.5 GB left"),
    (0.04, "🔴 Extra GB: <0.1 GB left"),
    (0.0, "⛔ Extra GB: 0.0 GB left"),
])
def test_extra_gb_line_shows_gb_left_with_zone_emoji(left, line):
    assert messages.bucket_block(Usage([extra(left)], None, None), with_order(["extra_gb"])) == [line]


def test_bonus_hidden_when_used_up_and_shown_with_data():
    used_up = Bucket("bonus", "Bonus", 1.7, 1.7)
    with_data = Bucket("bonus", "Bonus", 1.7, 0.2)
    main = b(40, 11.9)
    assert messages.bucket_block(Usage([main, used_up], None, None), CONFIG) == [
        "🟢 Main: 28.1 of 40 GB left (29% used)"]
    assert messages.bucket_block(Usage([main, with_data], None, None), CONFIG)[1] == (
        "🟢 Bonus: 1.5 of 1.7 GB left (11% used)")


def test_main_missing_is_reported_as_such():
    usage = Usage([extra(6.3)], "31-Dec", date(2026, 12, 31))
    assert messages.bucket_block(usage, CONFIG) == [
        "Main: not reported this time", "🟡 Extra GB: 6.3 GB left"]
    assert messages.internet_left(usage, CONFIG) is None


def test_internet_left_variants():
    main = b(40, 11.9)
    assert messages.internet_left(Usage([main, extra(6.3)], None, None), CONFIG) == (
        "Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)")
    assert messages.internet_left(Usage([main], None, None), CONFIG) == "Internet left: 28.1 GB (Main)"


# --- rounding once (Phase 3a, D9) ------------------------------------------------------

@pytest.mark.parametrize("value, expected", [(75.0 - 73.7, 1.3), (1.96, 2.0), (1.94, 1.9), (0.0, 0.0)])
def test_gb_rounds_once_to_one_decimal(value, expected):
    assert messages.gb(value) == expected


# --- alerts (Phase 3a, D7, D10) ----------------------------------------------------------

END = date(2026, 12, 31)


def usage_of(*buckets, cycle_end=END):
    return Usage(list(buckets), "31-Dec" if cycle_end else None, cycle_end)


def main_b(used):
    return Bucket("main", "Main", 40.0, used)


def addons_b(used, renews=date(2026, 12, 25)):
    return Bucket(f"addon:{YOUTH}", YOUTH, 20.0, used, renews=renews)


ALERTS = [
    # (key, passed, buckets, today, expected)
    ("main", [90], [main_b(36.0), extra(6.3)], date(2026, 12, 22),
     "🔴 Main passed 90% used\n4.0 of 40 GB left · then Extra GB (6.3 GB). Cycle ends 31 Dec (9 days)."),
    ("main", [75], [main_b(30.0)], date(2026, 12, 15),
     "🟠 Main passed 75% used\n10.0 of 40 GB left. Internet slows when Main runs out. "
     "Cycle ends 31 Dec (16 days)."),
    ("main", [75], [main_b(30.0), extra(0.0)], date(2026, 12, 15),
     "🟠 Main passed 75% used\n10.0 of 40 GB left. Internet slows when Main runs out. "
     "Cycle ends 31 Dec (16 days)."),
    ("main", [100], [main_b(40.0), extra(6.3)], date(2026, 12, 22),
     "⛔ Main used up\nNow using Extra GB: 6.3 GB left before slowdown. Cycle ends 31 Dec (9 days)."),
    ("main", [100], [main_b(40.0)], date(2026, 12, 22),
     "⛔ Main used up\nInternet slowed until 31 Dec, or buy Extra GB."),
    ("main", [75, 90, 100], [main_b(40.0), extra(6.3)], date(2026, 12, 22),
     "⛔ Main used up\nPassed 75, 90 and 100% since the last check.\n"
     "Now using Extra GB: 6.3 GB left before slowdown. Cycle ends 31 Dec (9 days)."),
    ("extra_gb", [5], [main_b(11.9), extra(4.8)], date(2026, 12, 22),
     "🟠 Extra GB: 4.8 GB left (below 5 GB)\nMain still has 28.1 GB left."),
    ("extra_gb", [1], [main_b(40.0), extra(0.9)], date(2026, 12, 22),
     "🔴 Extra GB: 0.9 GB left (below 1 GB)\nInternet slows when it runs out."),
    ("extra_gb", [0], [main_b(11.9), extra(0.0)], date(2026, 12, 22),
     "⛔ Extra GB used up\nMain still has 28.1 GB left."),
    ("extra_gb", [0], [main_b(40.0), extra(0.0)], date(2026, 12, 22),
     "⛔ Extra GB used up\nInternet slowed until 31 Dec, or buy a pack."),
    ("extra_gb", [5, 2, 1, 0], [main_b(40.0), extra(0.0)], date(2026, 12, 22),
     "⛔ Extra GB used up\nPassed 5, 2, 1 and 0 GB left since the last check.\n"
     "Internet slowed until 31 Dec, or buy a pack."),
    ("extra_gb", [10], [extra(9.0)], date(2026, 12, 22),
     "🟡 Extra GB: 9.0 GB left (below 10 GB)"),
    (f"addon:{YOUTH}", [75], [addons_b(15.0)], date(2026, 12, 22),
     f"🟠 {YOUTH} passed 75% used · renews in 3 days (25 Dec)\n5.0 of 20 GB left. Only add-on apps are affected."),
    (f"addon:{YOUTH}", [75, 100], [addons_b(20.0)], date(2026, 12, 24),
     f"⛔ {YOUTH} used up · renews tomorrow (25 Dec)\nPassed 75 and 100% since the last check.\n"
     "Only add-on apps are affected; normal internet continues."),
]


@pytest.mark.parametrize("key, passed, buckets, today, expected", ALERTS)
def test_alert_texts(key, passed, buckets, today, expected):
    usage = usage_of(*buckets)
    bucket = next(x for x in buckets if x.key == key)
    assert messages.alert(key, bucket, passed, usage, today) == expected


def test_alert_unknown_cycle_end():
    usage = usage_of(main_b(36.0), extra(6.3), cycle_end=None)
    assert messages.alert("main", usage.buckets[0], [90], usage, DUMP_DAY) == (
        "🔴 Main passed 90% used\n4.0 of 40 GB left · then Extra GB (6.3 GB).")
    usage = usage_of(main_b(40.0), cycle_end=None)
    assert messages.alert("main", usage.buckets[0], [100], usage, DUMP_DAY) == (
        "⛔ Main used up\nInternet slowed until the cycle resets, or buy Extra GB.")


def test_alert_age_suffix_on_headline():
    usage = usage_of(addons_b(15.0))
    today = date(2026, 12, 12)
    same_day = datetime(2026, 12, 12, 11, 0, tzinfo=TZ)
    other_day = datetime(2026, 12, 11, 23, 0, tzinfo=TZ)
    key = f"addon:{YOUTH}"
    text = messages.alert(key, usage.buckets[0], [75], usage, today, as_of=same_day)
    assert text.splitlines()[0] == f"🟠 {YOUTH} passed 75% used · renews in 13 days (25 Dec) · as of 11:00"
    text = messages.alert(key, usage.buckets[0], [75], usage, today, as_of=other_day)
    assert text.splitlines()[0] == f"🟠 {YOUTH} passed 75% used · renews in 13 days (25 Dec) · as of 11 Dec, 23:00"


# --- set-up (Phase 3a, D11) --------------------------------------------------------------

def test_setup_of_real_account():
    usage = real_usage()
    extra_gb = next(x for x in usage.buckets if x.key == "extra_gb")
    assert messages.setup(usage, DUMP_DAY, CONFIG, [(extra_gb, 10)]) == REAL_SETUP


def test_setup_passed_wording_and_none():
    usage = real_usage()
    by_key = {x.key: x for x in usage.buckets}
    text = messages.setup(usage, DUMP_DAY, CONFIG,
                          [(by_key["main"], 50), (by_key["extra_gb"], 0), (by_key[f"addon:{YOUTH}"], 100)])
    assert text.splitlines()[-1] == (
        f"Already passed (no alerts): Main 50%, Extra GB used up, {YOUTH} 100%.")
    assert not messages.setup(usage, DUMP_DAY, CONFIG, []).splitlines()[-1].startswith("Already")


def test_setup_without_buckets():
    usage = Usage([], None, None)
    lines = messages.setup(usage, DUMP_DAY, CONFIG, []).splitlines()
    assert lines[-1] == "No data buckets reported by MySLT."
    assert not any(line.startswith("Internet left") for line in lines)


def test_summary_header_shows_old_data_age():
    usage = real_usage()
    when = datetime(2026, 12, 6, 3, 0, tzinfo=TZ)
    assert messages.summary(usage, DUMP_DAY, CONFIG, as_of=when).splitlines()[0] == (
        "📊 SLT data · Sun 6 Dec · as of 03:00")


# --- new month (Phase 3a, D13) -------------------------------------------------------------

def test_new_month_message():
    assert messages.new_month(date(2027, 1, 31), date(2027, 1, 1)) == (
        "🔄 New billing cycle: ends 31 Jan (30 days). Alerts start again.")
    assert messages.new_month(None, date(2027, 1, 1)) == "🔄 New billing cycle. Alerts start again."


# --- forecast line (Phase 3a, D14) ----------------------------------------------------------

@pytest.mark.parametrize("fc, expected", [
    (rules.Forecast("lasts", rate=1.1), "📈 On track: at 1.1 GB/day, Main lasts until reset (31 Dec)."),
    (rules.Forecast("lasts", rate=0.0), "📈 On track: at 0.0 GB/day, Main lasts until reset (31 Dec)."),
    (rules.Forecast("runs_out", rate=3.284, run_out=date(2026, 12, 30), days_before=1),
     "⚠️ At 3.3 GB/day, Main runs out around 30 Dec, 1 day before reset."),
    (rules.Forecast("runs_out", rate=1.983, run_out=date(2026, 12, 20), days_before=11),
     "⚠️ At 2.0 GB/day, Main runs out around 20 Dec, 11 days before reset."),
    (rules.Forecast("used_up", days_before=3), "⛔ Main is used up, 3 days before reset."),
    (rules.Forecast("used_up", days_before=1), "⛔ Main is used up, 1 day before reset."),
    (rules.Forecast("used_up", days_before=0), "⛔ Main is used up; it resets today."),
    (rules.Forecast("too_early"), "📈 Too early to forecast (first day of the cycle)."),
    (rules.Forecast("no_main"), "📈 No forecast: Main quota not reported."),
    (rules.Forecast("no_end"), "📈 No forecast: cycle end date not reported."),
])
def test_forecast_line(fc, expected):
    assert messages.forecast_line(fc, date(2026, 12, 31)) == expected


# --- add-ons by name (Phase 3b D2, D6, D11) ---------------------------------------------

@pytest.mark.parametrize("renews, today, suffix", [
    (date(2026, 12, 18), date(2026, 12, 12), " · renews in 6 days (18 Dec)"),
    (date(2026, 12, 18), date(2026, 12, 16), " · renews in 2 days (18 Dec)"),
    (date(2026, 12, 18), date(2026, 12, 17), " · renews tomorrow (18 Dec)"),
    (date(2026, 12, 18), date(2026, 12, 18), " · renews today (18 Dec)"),
    (date(2027, 1, 1), date(2026, 12, 28), " · renews in 4 days (1 Jan)"),
    (None, date(2026, 12, 12), ""),
])
def test_renews_suffix(renews, today, suffix):
    assert messages.renews_suffix(addons_b(3.6, renews=renews), today) == suffix


def test_add_on_lines_in_summary_order_and_numbered():
    second = Bucket(f"addon:{YOUTH} #2", f"{YOUTH} #2", 20.0, 1.0, renews=date(2026, 12, 21))
    usage = usage_of(main_b(11.9), addons_b(3.6, renews=date(2026, 12, 18)), second)
    assert messages.bucket_block(usage, CONFIG, date(2026, 12, 12)) == [
        "🟢 Main: 28.1 of 40 GB left (29% used)",
        f"🟢 {YOUTH}: 16.4 of 20 GB left (18% used) · renews in 6 days (18 Dec)",
        f"🟢 {YOUTH} #2: 19.0 of 20 GB left (5% used) · renews in 9 days (21 Dec)",
    ]


def test_add_ons_left_out_when_not_in_buckets():
    usage = usage_of(main_b(11.9), addons_b(3.6))
    assert messages.bucket_block(usage, with_order(["main"]), DUMP_DAY) == [
        "🟢 Main: 28.1 of 40 GB left (29% used)"]


def test_setup_names_the_add_on_alert_points_once():
    lines = messages.setup(real_usage(), DUMP_DAY, CONFIG, []).splitlines()
    assert lines[3] == "Extra GB alerts at 10, 5, 2, 1, 0 GB left. Add-ons alerts at 75, 100% used."


def test_addons_failing_message():
    since = datetime(2026, 12, 21, 10, 5, tzinfo=TZ)
    assert messages.addons_failing(since) == (
        "⚠️ Can't read add-on details\nFailing since Mon 21 Dec, 10:05.\n"
        "Add-ons show the total only; Main and Extra GB alerts continue.")


def test_addons_total_line_says_details_not_available():
    usage = usage_of(main_b(11.9), Bucket("addons", "Add-ons", 20.0, 13.4))
    assert messages.bucket_block(usage, CONFIG, DUMP_DAY)[1] == (
        "🟡 Add-ons: 6.6 of 20 GB left (67% used) · details not available")


# --- health alert (message-formats §5, Phase 4 D4) ---------------------------------

@pytest.mark.parametrize("kind, words", [
    ("login", "login rejected"), ("gateway", "MySLT gateway error"),
    ("timeout", "timeout"), ("unexpected", "unexpected response"), ("other", "unexpected response"),
])
def test_failure_reason(kind, words):
    assert messages.failure_reason(kind) == words


def test_health_message_example():
    last_ok = datetime(2026, 12, 3, 5, 5, tzinfo=TZ)
    now = datetime(2026, 12, 4, 7, 50, tzinfo=TZ)        # 26 h 45 min later
    assert messages.health(last_ok, now, "login") == (
        "⚠️ Can't read SLT usage\n"
        "No successful read for 26 h (last: Thu 3 Dec, 05:05).\n"
        "Last error: login rejected.\n"
        "Checks continue every hour.")


def test_health_message_never_read():
    text = messages.health(None, datetime(2026, 12, 4, 7, 5, tzinfo=TZ), "timeout")
    assert text.splitlines()[1] == "No successful read since setup."
    assert text.splitlines()[2] == "Last error: timeout."


# --- run report (message-formats "Run report", Phase 4 D11) --------------------------

def test_run_report_read_worked():
    usage = usage_of(main_b(24.8), Bucket("extra_gb", "Extra GB", 80.0, 71.6), addons_b(3.6),
                     Bucket("bonus", "Bonus", 1.7, 0.2))
    assert messages.run_report(usage, CONFIG, 0) == (
        f"Main 62% used · Extra GB 8.4 GB left · {YOUTH} 18% used · sent 0 messages")


def test_run_report_add_ons_total_and_missing_buckets():
    usage = usage_of(Bucket("addons", "Add-ons", 20.0, 13.4))
    assert messages.run_report(usage, CONFIG, 1) == "Add-ons 67% used · sent 1 message"


def test_run_report_read_failed():
    assert messages.run_report(None, CONFIG, 1, kind="login") == (
        "Read failed: login rejected · sent 1 message")
    assert messages.read_failed("gateway") == "Read failed: MySLT gateway error"
