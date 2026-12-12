"""rules.run and helpers (Phase 3a). Table-driven where possible; no I/O."""

import copy
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from slt_alert import rules
from slt_alert.slt import Bucket, Usage

TZ = ZoneInfo("Asia/Colombo")
TODAY = date(2026, 12, 6)
EARLY = datetime(2026, 12, 6, 6, 0, tzinfo=TZ)     # before 07:00: no summary due
CONFIG = {
    "timezone": "Asia/Colombo",
    "thresholds": {"main": [50, 75, 90, 100], "addons": [75, 100], "extra_gb_left": [10, 5, 2, 1, 0]},
    "summary": {"after": "07:00"},
    "health": {"alert_after_hours": 24},
    "buckets": ["main", "extra_gb", "addons", "bonus"],
}
PCT = [50, 75, 90, 100]
YOUTH = "Youth Add-on (7 days)"
ADDON = f"addon:{YOUTH}"
RENEWS = date(2026, 12, 12)        # 6 days after TODAY
HEAD_75 = f"🟠 {YOUTH} passed 75% used · renews in 6 days (12 Dec)"
GB = [10, 5, 2, 1, 0]


def usage(main=11.9, extra_left=6.3, addons=13.4, bonus=1.7, expiry="31-Dec", reported_at=None):
    buckets = []
    if main is not None:
        buckets.append(Bucket("main", "Main", 40.0, main))
    if extra_left is not None:
        buckets.append(Bucket("extra_gb", "Extra GB", 80.0, 80.0 - extra_left))
    if addons is not None:
        buckets.append(Bucket(ADDON, YOUTH, 20.0, addons, renews=RENEWS))
    if bonus is not None:
        buckets.append(Bucket("bonus", "Bonus", 1.7, bonus))
    return Usage(buckets, expiry, date(2026, 12, 31) if expiry else None, reported_at)


def state(**levels):
    """A baselined state for usage() defaults, summary already sent today."""
    base = {"main": 0, "extra_gb": 1, ADDON: 0}
    base.update(levels)
    return {"cycle": "31-Dec", "pending_cycle": None, "levels": base,
            "main_used": 11.9, "last_summary": "2026-12-06"}


def texts(result):
    return [step.text for step in result.steps]


# --- level -------------------------------------------------------------------------

@pytest.mark.parametrize("used, expected", [(19.6, 0), (20.0, 1), (39.9, 3), (40.0, 4)])
def test_level_pct(used, expected):
    assert rules.level(Bucket("main", "Main", 40.0, used), "pct", PCT) == expected


@pytest.mark.parametrize("left, expected", [(10.0, 0), (9.96, 0), (9.94, 1), (4.99, 1),
                                            (0.04, 4), (0.0, 5)])
def test_level_gb_left_uses_rounded_value(left, expected):
    assert rules.level(Bucket("extra_gb", "Extra GB", 80.0, 80.0 - left), "gb_left", GB) == expected


# --- baseline (D11) -------------------------------------------------------------------

def test_baseline_sends_only_setup_and_records_levels():
    result = rules.run({}, usage(), datetime(2026, 12, 6, 7, 5, tzinfo=TZ), CONFIG)
    assert len(result.steps) == 1
    assert result.steps[0].text.startswith("✅ SLT usage alerts running")
    assert "Already passed (no alerts): Extra GB below 10 GB." in result.steps[0].text
    assert result.state == {"cycle": "31-Dec", "pending_cycle": None,
                            "levels": {"main": 0, "extra_gb": 1, ADDON: 0},
                            "main_used": 11.9, "last_summary": "2026-12-06",
                            "last_ok": "2026-12-06T07:05:00+05:30"}
    assert result.steps[0].state == result.state


def test_baseline_before_summary_time_leaves_summary_due():
    result = rules.run({}, usage(), datetime(2026, 12, 6, 3, 0, tzinfo=TZ), CONFIG)
    assert "last_summary" not in result.state


def test_baseline_with_force_summary_is_still_only_setup():
    result = rules.run({}, usage(), EARLY, CONFIG, force_summary=True)
    assert len(result.steps) == 1 and result.steps[0].text.startswith("✅")


# --- rising levels (D6, D7) --------------------------------------------------------------

def test_main_crossing_50_sends_one_alert():
    result = rules.run(state(), usage(main=20.4), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(result)] == ["🟡 Main passed 50% used"]
    assert result.state["levels"]["main"] == 1


def test_jump_to_used_up_lists_every_point():
    result = rules.run(state(), usage(main=40.0), EARLY, CONFIG)
    (text,) = texts(result)
    assert text.splitlines()[:2] == ["⛔ Main used up", "Passed 50, 75, 90 and 100% since the last check."]
    assert result.state["levels"]["main"] == 4


def test_same_level_again_sends_nothing():
    result = rules.run(state(main=1), usage(main=20.4), EARLY, CONFIG)
    assert texts(result) == []


def test_extra_gb_below_5():
    result = rules.run(state(), usage(extra_left=4.9), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(result)] == ["🟠 Extra GB: 4.9 GB left (below 5 GB)"]
    assert result.state["levels"]["extra_gb"] == 2


def test_addons_75():
    result = rules.run(state(), usage(addons=15.2), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(result)] == [HEAD_75]


def test_alerts_follow_bucket_order_and_states_accumulate():
    result = rules.run(state(), usage(main=20.4, extra_left=4.9, addons=15.2), EARLY, CONFIG)
    assert [t.split()[1] for t in texts(result)] == ["Main", "Extra", "Youth"]
    first, second, third = (step.state["levels"] for step in result.steps)
    assert first == {"main": 1, "extra_gb": 1, ADDON: 0}
    assert second == {"main": 1, "extra_gb": 2, ADDON: 0}
    assert third == {"main": 1, "extra_gb": 2, ADDON: 1}
    assert result.state == result.steps[-1].state


# --- lowering levels: any rise counts (D6) ------------------------------------------------

def test_topping_up_extra_gb_rearms_below_2():
    s = state(extra_gb=3)                                  # was below 2 GB
    lowered = rules.run(s, usage(extra_left=2.8), EARLY, CONFIG)
    assert texts(lowered) == []
    assert lowered.state["levels"]["extra_gb"] == 2
    again = rules.run(lowered.state, usage(extra_left=1.9), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(again)] == ["🔴 Extra GB: 1.9 GB left (below 2 GB)"]


def test_addon_renewal_rearms_silently():
    renewed = rules.run(state(**{ADDON: 2}), usage(addons=0.2), EARLY, CONFIG)
    assert texts(renewed) == []
    assert renewed.state["levels"][ADDON] == 0
    later = rules.run(renewed.state, usage(addons=15.0), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(later)] == [HEAD_75]


# --- missing buckets (D6, D16) --------------------------------------------------------------

def test_missing_extra_gb_is_forgotten_and_alerts_when_back():
    gone = rules.run(state(), usage(extra_left=None), EARLY, CONFIG)
    assert texts(gone) == []
    assert "extra_gb" not in gone.state["levels"]
    back = rules.run(gone.state, usage(extra_left=5.0), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(back)] == ["🟡 Extra GB: 5.0 GB left (below 10 GB)"]


def test_missing_main_keeps_its_level_and_used():
    s = state(main=2)
    s["main_used"] = 30.0
    result = rules.run(s, usage(main=None), EARLY, CONFIG)
    assert texts(result) == []
    assert result.state["levels"]["main"] == 2
    assert result.state["main_used"] == 30.0


def test_bonus_never_alerts():
    assert texts(rules.run(state(), usage(bonus=1.7), EARLY, CONFIG)) == []
    assert "bonus" not in rules.run(state(), usage(), EARLY, CONFIG).state["levels"]


def test_untracked_buckets_are_ignored():
    config = {**CONFIG, "buckets": ["main", "bonus"]}
    assert texts(rules.run(state(), usage(extra_left=1.0, addons=20.0), EARLY, config)) == []


# --- purity and bookkeeping (D19) -------------------------------------------------------------

def test_run_does_not_mutate_input_and_keeps_unknown_keys():
    s = state()
    s["note"] = "kept as is"
    before = copy.deepcopy(s)
    result = rules.run(s, usage(main=20.4), EARLY, CONFIG)
    assert s == before
    assert result.state["note"] == "kept as is"


def test_main_used_is_updated():
    assert rules.run(state(), usage(main=12.5), EARLY, CONFIG).state["main_used"] == 12.5


# --- data age (D15) ----------------------------------------------------------------------------

def test_old_data_adds_as_of_to_alert_headline():
    old = rules.run(state(), usage(addons=15.2, reported_at=EARLY - timedelta(hours=3)), EARLY, CONFIG)
    assert texts(old)[0].splitlines()[0] == HEAD_75 + " · as of 03:00"
    fresh = rules.run(state(), usage(addons=15.2, reported_at=EARLY - timedelta(hours=1)), EARLY, CONFIG)
    assert texts(fresh)[0].splitlines()[0] == HEAD_75


# --- daily summary (D12) ---------------------------------------------------------------------

def at(hour, minute=0, day=6):
    return datetime(2026, 12, day, hour, minute, tzinfo=TZ)


def not_sent_today():
    s = state()
    s["last_summary"] = "2026-12-05"
    return s


@pytest.mark.parametrize("when, due", [(at(6, 59), False), (at(7, 0), True), (at(9, 30), True)])
def test_summary_after_seven_once_a_day(when, due):
    result = rules.run(not_sent_today(), usage(), when, CONFIG)
    assert [t.startswith("📊") for t in texts(result)] == ([True] if due else [])
    if due:
        assert result.state["last_summary"] == "2026-12-06"


def test_summary_already_sent_today_is_not_repeated():
    assert texts(rules.run(state(), usage(), at(7, 5), CONFIG)) == []


def test_summary_next_day_late_cron():
    result = rules.run(state(), usage(), at(9, 30, day=7), CONFIG)
    assert len(result.steps) == 1 and result.steps[0].text.startswith("📊 SLT data · Mon 7 Dec")
    assert result.state["last_summary"] == "2026-12-07"


def test_summary_time_is_local_even_for_utc_now():
    utc_now = datetime(2026, 12, 6, 1, 35, tzinfo=ZoneInfo("UTC"))   # 07:05 SLST
    assert len(rules.run(not_sent_today(), usage(), utc_now, CONFIG).steps) == 1


def test_force_summary_at_three_sends_and_records():
    result = rules.run(state(), usage(), at(3, 0), CONFIG, force_summary=True)
    assert len(result.steps) == 1 and result.steps[0].text.startswith("📊")
    assert result.state["last_summary"] == "2026-12-06"


def test_summary_comes_after_alerts():
    result = rules.run(not_sent_today(), usage(main=20.4), at(7, 5), CONFIG)
    assert [t[:1] for t in texts(result)] == ["🟡", "📊"]
    assert result.steps[1].state["levels"]["main"] == 1
    assert result.steps[0].state.get("last_summary") == "2026-12-05"


# --- new month (D13) ---------------------------------------------------------------------------

JAN1 = datetime(2027, 1, 1, 0, 5, tzinfo=TZ)


def jan(main_used, expiry="31-Jan"):
    end = {"31-Jan": date(2027, 1, 31), "31-Dec": date(2026, 12, 31)}.get(expiry)
    return Usage([Bucket("main", "Main", 40.0, main_used)], expiry, end)


def december_end():
    """Main used up in December; summary already sent on 1 Jan so it stays out of the way."""
    return {"cycle": "31-Dec", "pending_cycle": None, "levels": {"main": 4},
            "main_used": 40.0, "last_summary": "2027-01-01"}


def test_new_month_when_date_changes_and_used_drops():
    result = rules.run(december_end(), jan(0.2), JAN1, CONFIG)
    assert texts(result) == ["🔄 New billing cycle: ends 31 Jan (30 days). Alerts start again."]
    assert result.state["cycle"] == "31-Jan"
    assert result.state["pending_cycle"] is None
    assert result.state["levels"]["main"] == 0
    assert result.state["main_used"] == 0.2


def test_date_changed_but_used_not_reset_waits():
    waiting = rules.run(december_end(), jan(40.0), JAN1, CONFIG)
    assert texts(waiting) == []
    assert waiting.state["cycle"] == "31-Dec"
    assert waiting.state["levels"]["main"] == 4
    assert waiting.state["pending_cycle"] == {"expiry": "31-Jan", "since": JAN1.isoformat()}
    reset = rules.run(waiting.state, jan(0.3), JAN1 + timedelta(hours=1), CONFIG)
    assert texts(reset) == ["🔄 New billing cycle: ends 31 Jan (30 days). Alerts start again."]
    assert reset.state["pending_cycle"] is None


def test_waiting_keeps_the_first_seen_time():
    waiting = rules.run(december_end(), jan(40.0), JAN1, CONFIG)
    still = rules.run(waiting.state, jan(40.0), JAN1 + timedelta(hours=2), CONFIG)
    assert still.state["pending_cycle"]["since"] == JAN1.isoformat()


def test_new_month_accepted_after_six_hours_anyway():
    waiting = rules.run(december_end(), jan(40.0), JAN1, CONFIG)
    late = rules.run(waiting.state, jan(40.0), JAN1 + timedelta(hours=6), CONFIG)
    assert texts(late)[0].startswith("🔄 New billing cycle")
    assert late.state["cycle"] == "31-Jan"


def test_used_drop_without_date_change_is_not_a_new_month():
    s = december_end()
    s["levels"]["main"], s["main_used"] = 2, 30.0
    result = rules.run(s, jan(5.0, expiry="31-Dec"), JAN1, CONFIG)
    assert texts(result) == []
    assert result.state["levels"]["main"] == 0
    assert result.state["cycle"] == "31-Dec"


def test_null_expiry_keeps_the_cycle():
    result = rules.run(december_end(), jan(0.2, expiry=None), JAN1, CONFIG)
    assert texts(result) == []
    assert result.state["cycle"] == "31-Dec"


def test_unknown_stored_cycle_is_filled_in_silently():
    s = december_end()
    s["cycle"] = None
    result = rules.run(s, jan(0.2), JAN1, CONFIG)
    assert texts(result) == []
    assert result.state["cycle"] == "31-Jan"


def test_new_month_then_main_alert_in_the_same_check():
    result = rules.run(december_end(), jan(21.0), JAN1, CONFIG)
    assert [t.splitlines()[0] for t in texts(result)] == [
        "🔄 New billing cycle: ends 31 Jan (30 days). Alerts start again.",
        "🟡 Main passed 50% used",
    ]
    assert result.steps[0].state["levels"]["main"] == 0
    assert result.steps[1].state["levels"]["main"] == 1


# --- forecast (D14) ----------------------------------------------------------------------------

@pytest.mark.parametrize("end, start", [
    (date(2026, 12, 31), date(2026, 11, 30)),
    (date(2027, 3, 31), date(2027, 2, 28)),
    (date(2028, 3, 31), date(2028, 2, 29)),
    (date(2027, 1, 15), date(2026, 12, 15)),
])
def test_cycle_start_is_one_calendar_month_back(end, start):
    assert rules.cycle_start(end) == start


def main_usage(limit, used, end=date(2026, 12, 31)):
    return Usage([Bucket("main", "Main", limit, used)], "31-Dec" if end else None, end)


def test_forecast_worked_example_from_message_formats():
    fc = rules.forecast(main_usage(100.0, 62.4), date(2026, 12, 19))
    assert (fc.kind, round(fc.rate, 1), fc.run_out, fc.days_before) == (
        "runs_out", 3.3, date(2026, 12, 30), 1)


def test_forecast_real_fixture():
    fc = rules.forecast(main_usage(40.0, 11.9), date(2026, 12, 6))
    assert (fc.kind, round(fc.rate, 1), fc.run_out, fc.days_before) == (
        "runs_out", 2.0, date(2026, 12, 20), 11)


@pytest.mark.parametrize("u, today, kind", [
    (Usage([], "31-Dec", date(2026, 12, 31)), date(2026, 12, 6), "no_main"),
    (main_usage(40.0, 11.9, end=None), date(2026, 12, 6), "no_end"),
    (main_usage(40.0, 40.0), date(2026, 12, 28), "used_up"),
    (main_usage(40.0, 1.0), date(2026, 11, 30), "too_early"),
    (main_usage(40.0, 0.0), date(2026, 12, 5), "lasts"),
    (main_usage(100.0, 20.9), date(2026, 12, 19), "lasts"),
])
def test_forecast_kinds(u, today, kind):
    assert rules.forecast(u, today).kind == kind


def test_forecast_used_up_counts_days_to_reset():
    assert rules.forecast(main_usage(40.0, 40.0), date(2026, 12, 28)).days_before == 3


def test_forecast_lasting_until_exactly_the_reset_is_on_track():
    # 30.0 used in 30 days = 1.0/day; 1.0 left -> run-out 31 Dec = reset day.
    fc = rules.forecast(main_usage(31.0, 30.0), date(2026, 12, 30))
    assert fc.kind == "lasts"


def test_summary_step_includes_the_forecast():
    result = rules.run(not_sent_today(), usage(), at(7, 5), CONFIG)
    assert result.steps[-1].text.splitlines()[-1] == (
        "⚠️ At 2.0 GB/day, Main runs out around 20 Dec, 11 days before reset.")


# --- add-ons by name (Phase 3b D2, D3, D4, D9) ------------------------------------------

def with_addons(base, *addons):
    """usage() with its add-on replaced by the given named add-on buckets."""
    return Usage([b for b in base.buckets if not b.key.startswith("addon:")] + list(addons),
                 base.expiry, base.cycle_end, base.reported_at)


def youth(used, renews=RENEWS, n=1):
    label = YOUTH if n == 1 else f"{YOUTH} #{n}"
    return Bucket(f"addon:{label}", label, 20.0, used, renews=renews)


def test_addon_used_up_then_renewed_is_silent_then_warns_again():
    used_up = rules.run(state(**{ADDON: 1}), usage(addons=20.0), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(used_up)] == [
        f"⛔ {YOUTH} used up · renews in 6 days (12 Dec)"]
    renewed_usage = with_addons(usage(), youth(0.0, renews=date(2026, 12, 19)))
    renewed = rules.run(used_up.state, renewed_usage, EARLY, CONFIG)
    assert texts(renewed) == []                                  # no renewal message (D8)
    assert renewed.state["levels"][ADDON] == 0                   # re-armed by the used drop (D3)


def test_addon_date_change_alone_does_nothing():
    moved = with_addons(usage(), youth(20.0, renews=date(2026, 12, 19)))
    result = rules.run(state(**{ADDON: 2}), moved, EARLY, CONFIG)
    assert texts(result) == []
    assert result.state["levels"][ADDON] == 2


def test_addon_missing_is_forgotten_and_alerts_when_back():
    gone = rules.run(state(**{ADDON: 1}), usage(addons=None), EARLY, CONFIG)
    assert texts(gone) == []
    assert ADDON not in gone.state["levels"]
    back = rules.run(gone.state, usage(addons=16.0), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(back)] == [HEAD_75]


def test_same_name_addons_warn_independently():
    both = with_addons(usage(), youth(16.0), youth(2.0, renews=date(2026, 12, 15), n=2))
    result = rules.run(state(), both, EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(result)] == [HEAD_75]
    assert result.state["levels"][ADDON] == 1
    assert result.state["levels"][f"{ADDON} #2"] == 0


def test_phase_3a_addons_level_is_dropped_and_warns_once_more():
    old = state()
    old["levels"] = {"main": 0, "extra_gb": 1, "addons": 1}      # 3a: one total, 75% passed
    result = rules.run(old, usage(addons=16.0), EARLY, CONFIG)   # 80%
    assert [t.splitlines()[0] for t in texts(result)] == [HEAD_75]   # accepted repeat (D9)
    assert result.state["levels"] == {"main": 0, "extra_gb": 1, ADDON: 1}


def test_baseline_records_and_names_each_addon():
    two = with_addons(usage(), youth(16.0), youth(2.0, n=2))
    result = rules.run({}, two, datetime(2026, 12, 6, 7, 5, tzinfo=TZ), CONFIG)
    assert result.state["levels"] == {"main": 0, "extra_gb": 1, ADDON: 1, f"{ADDON} #2": 0}
    assert result.steps[0].text.splitlines()[-1] == (
        f"Already passed (no alerts): Extra GB below 10 GB, {YOUTH} 75%.")


def test_addons_not_in_buckets_never_alert():
    config = {**CONFIG, "buckets": ["main", "extra_gb"]}
    result = rules.run(state(), usage(addons=20.0), EARLY, config)
    assert texts(result) == []
    assert ADDON not in result.state["levels"]


# --- add-ons list fails (Phase 3b D6, D10) ----------------------------------------------

def failed(base=None, total=13.4):
    """usage() as main.read_usage builds it when only the add-ons list failed."""
    base = base or usage()
    buckets = [b for b in base.buckets if not b.key.startswith("addon:")]
    if total is not None:
        buckets.insert(2, Bucket("addons", "Add-ons", 20.0, total))
    return Usage(buckets, base.expiry, base.cycle_end, base.reported_at, addons_failed=True)


MON = datetime(2026, 12, 21, 10, 5, tzinfo=TZ)


def top(**keys):
    """state() with top-level keys changed (state() itself takes levels)."""
    return {**state(), **keys}
FAIL_HEAD = "⚠️ Can't read add-on details"


def test_failed_list_sends_no_addon_alert_and_keeps_levels():
    result = rules.run(state(**{ADDON: 1}), failed(total=20.0), EARLY, CONFIG)
    assert texts(result) == []
    assert result.state["levels"][ADDON] == 1
    assert "addons" not in result.state["levels"]


def test_failed_list_still_sends_main_alerts():
    result = rules.run(state(), failed(usage(main=20.4)), EARLY, CONFIG)
    assert [t.splitlines()[0] for t in texts(result)] == ["🟡 Main passed 50% used"]


def test_crossing_during_failure_alerts_once_when_the_list_is_back():
    during = rules.run(state(), failed(total=15.6), EARLY, CONFIG)
    assert texts(during) == []
    back = rules.run(during.state, usage(addons=16.0), EARLY + timedelta(hours=1), CONFIG)
    assert [t.splitlines()[0] for t in texts(back)] == [HEAD_75]
    again = rules.run(back.state, usage(addons=16.2), EARLY + timedelta(hours=2), CONFIG)
    assert texts(again) == []


def test_summary_shows_the_total_while_the_list_fails():
    result = rules.run(top(last_summary="2026-12-05"), failed(), datetime(2026, 12, 6, 7, 5, tzinfo=TZ), CONFIG)
    assert "🟡 Add-ons: 6.6 of 20 GB left (67% used) · details not available" in texts(result)[-1].splitlines()


def run_hours(first_state, hours):
    """Run hourly from MON with the list failing; return {hours after MON: texts}."""
    current, sent = first_state, {}
    for h in hours:
        result = rules.run(current, failed(), MON + timedelta(hours=h), CONFIG)
        current = result.state
        sent[h] = [t for t in texts(result) if t.startswith(FAIL_HEAD)]
    return current, sent


def test_failure_warning_after_24_hours_then_once_per_24_hours():
    start = top()                                  # summaries are filtered out below
    final, sent = run_hours(start, range(0, 50))
    warned_at = [h for h, msgs in sent.items() if msgs]
    assert warned_at == [24, 48]
    assert sent[24] == [f"{FAIL_HEAD}\nFailing since Mon 21 Dec, 10:05.\n"
                        "Add-ons show the total only; Main and Extra GB alerts continue."]
    assert final["addons_failure"]["since"] == MON.isoformat()


def test_first_failure_records_since_without_message():
    result = rules.run(top(last_summary="2026-12-21"), failed(), MON, CONFIG)
    assert texts(result) == []
    assert result.state["addons_failure"] == {"since": MON.isoformat(), "warned": None}


def test_success_clears_the_failure_silently():
    failing = top(last_summary="2026-12-22",
                  addons_failure={"since": MON.isoformat(), "warned": MON.isoformat()})
    result = rules.run(failing, usage(), MON + timedelta(hours=30), CONFIG)
    assert texts(result) == []
    assert "addons_failure" not in result.state


def test_failure_warning_comes_after_alerts_and_before_summary():
    failing = top(last_summary="2026-12-21",
                  addons_failure={"since": (MON - timedelta(hours=24)).isoformat(), "warned": None})
    result = rules.run(failing, failed(usage(main=20.4)), MON.replace(day=22, hour=7), CONFIG)
    heads = [t.splitlines()[0] for t in texts(result)]
    assert heads == ["🟡 Main passed 50% used", FAIL_HEAD, "📊 SLT data · Tue 22 Dec"]
    assert result.steps[1].state["addons_failure"]["warned"] == MON.replace(day=22, hour=7).isoformat()
    assert result.steps[0].state["addons_failure"]["warned"] is None


def test_failure_on_first_run_is_recorded_in_the_baseline():
    result = rules.run({}, failed(), MON, CONFIG)
    assert result.state["addons_failure"] == {"since": MON.isoformat(), "warned": None}


def test_no_failure_warning_when_addons_not_tracked():
    config = {**CONFIG, "buckets": ["main", "extra_gb"]}
    failing = top(last_summary="2026-12-21",
                  addons_failure={"since": (MON - timedelta(hours=30)).isoformat(), "warned": None})
    assert texts(rules.run(failing, failed(), MON, config)) == []


# --- the weekly renewal, end to end (Phase 3b plan 5.3) ---------------------------------
# Account holder, 12 Dec: at renewal the same add-on shows 0 used and a date 7 days later,
# right at the renewal time; a used-up add-on stays listed as 20 of 20 until then.

import json
from pathlib import Path

from slt_alert import slt

ADDONS_REAL = json.loads((Path(__file__).parent / "fixtures" / "addons_real.json").read_text())


def addons_reply(used, expiry):
    reply = copy.deepcopy(ADDONS_REAL)
    line = reply["dataBundle"]["usageDetails"][0]
    line.update(used=str(used), remaining=str(20.0 - used), expiry_date=expiry)
    return reply


def test_weekly_renewal_replay():
    base = usage(addons=None)                     # the usage reply's total is replaced by the list
    config = CONFIG
    current = state(**{ADDON: 1})
    current["last_summary"] = "2026-12-18"
    seen = []
    for when, used, expiry in [
        (datetime(2026, 12, 18, 20, 5, tzinfo=TZ), 20.0, "18-Dec"),   # used up before renewal
        (datetime(2026, 12, 18, 21, 5, tzinfo=TZ), 20.0, "18-Dec"),   # still listed 20 of 20
        (datetime(2026, 12, 18, 22, 5, tzinfo=TZ), 0.0, "25-Dec"),    # renewed at ~21:32
        (datetime(2026, 12, 19, 7, 5, tzinfo=TZ), 1.2, "25-Dec"),     # next morning summary
    ]:
        named = slt.parse_addons(addons_reply(used, expiry), when.date())
        result = rules.run(current, slt.with_addons(base, named), when, config)
        current = result.state
        seen.append((texts(result), current["levels"][ADDON]))

    assert seen[0] == ([f"⛔ {YOUTH} used up · renews today (18 Dec)\n"
                        "Only add-on apps are affected; normal internet continues."], 2)
    assert seen[1] == ([], 2)                     # no repeat while still used up
    assert seen[2] == ([], 0)                     # renewal: silent, re-armed (D3, D8)
    summary_lines = seen[3][0][-1].splitlines()
    assert f"🟢 {YOUTH}: 18.8 of 20 GB left (6% used) · renews in 6 days (25 Dec)" in summary_lines


# --- health alert (Phase 4 D2, D3, D5) ---------------------------------------------

MON_0905 = datetime(2026, 12, 14, 9, 5, tzinfo=TZ)


def hat(day, hour, minute=5):
    return datetime(2026, 12, day, hour, minute, tzinfo=TZ)


def test_good_read_records_last_ok_and_clears_read_failure():
    old = {**state(), "read_failure": {"since": hat(6, 3).isoformat(), "warned": None}}
    result = rules.run(old, usage(), EARLY, CONFIG)
    assert result.state["last_ok"] == EARLY.isoformat()
    assert "read_failure" not in result.state
    assert texts(result) == []          # no recovery message


def test_baseline_records_last_ok():
    result = rules.run({}, usage(), EARLY, CONFIG)
    assert result.state["last_ok"] == EARLY.isoformat()


def test_health_timeline():
    """Login broken from Mon 14 Dec 10:00 (requirements timeline)."""
    current = rules.run(state(), usage(), MON_0905, CONFIG).state
    assert current["last_ok"] == MON_0905.isoformat()

    expected = {
        hat(14, 10): None,          # first failure: silent
        hat(15, 9, 4): None,        # 23 h 59 min since last_ok
        hat(15, 9, 5): "alert",     # 24 h
        hat(15, 10): None,
        hat(16, 9, 4): None,        # warned 23 h 59 min ago
        hat(16, 9, 5): "alert",     # again after 24 h
    }
    for now, outcome in expected.items():
        result = rules.read_failed(current, now, CONFIG, "login")
        if outcome is None:
            assert texts(result) == [], now
        else:
            (text,) = texts(result)
            assert text.startswith("⚠️ Can't read SLT usage"), now
            assert result.steps[0].state["read_failure"]["warned"] == now.isoformat()
        current = result.state
    assert current["read_failure"]["since"] == hat(14, 10).isoformat()
    assert current["last_ok"] == MON_0905.isoformat()

    back = rules.run(current, usage(), hat(16, 12), CONFIG)
    assert "read_failure" not in back.state
    assert back.state["last_ok"] == hat(16, 12).isoformat()
    assert not any("Can't read" in t for t in texts(back))


def test_health_alert_text_uses_last_ok_and_kind():
    current = {**state(), "last_ok": hat(14, 9).isoformat(),
               "read_failure": {"since": hat(14, 10).isoformat(), "warned": None}}
    (text,) = texts(rules.read_failed(current, hat(15, 11), CONFIG, "gateway"))
    assert text == ("⚠️ Can't read SLT usage\n"
                    "No successful read for 26 h (last: Mon 14 Dec, 09:05).\n"
                    "Last error: MySLT gateway error.\n"
                    "Checks continue every hour.")


def test_health_alert_after_configured_hours():
    config = {**CONFIG, "health": {"alert_after_hours": 6}}
    current = {**state(), "last_ok": MON_0905.isoformat(),
               "read_failure": {"since": hat(14, 10).isoformat(), "warned": None}}
    assert texts(rules.read_failed(current, hat(14, 15, 4), config, "login")) == []
    assert len(texts(rules.read_failed(current, hat(14, 15, 5), config, "login"))) == 1


def test_health_default_hours_without_health_config():
    config = {k: v for k, v in CONFIG.items() if k != "health"}
    current = {**state(), "last_ok": MON_0905.isoformat(),
               "read_failure": {"since": hat(14, 10).isoformat(), "warned": None}}
    assert len(texts(rules.read_failed(current, hat(15, 9), config, "timeout"))) == 1


def test_read_failed_leaves_everything_else_alone():
    before = {**state(), "last_ok": MON_0905.isoformat()}
    snapshot = copy.deepcopy(before)
    result = rules.read_failed(before, hat(14, 10), CONFIG, "login")
    assert before == snapshot           # pure
    rest = {k: v for k, v in result.state.items() if k != "read_failure"}
    assert rest == snapshot


def test_failed_first_read_then_good_read_baselines():
    first = rules.read_failed({}, hat(14, 10), CONFIG, "login")
    assert texts(first) == []
    assert first.state == {"read_failure": {"since": hat(14, 10).isoformat(), "warned": None}}

    (text,) = texts(rules.read_failed(first.state, hat(15, 10), CONFIG, "login"))
    assert "No successful read since setup." in text

    good = rules.run(first.state, usage(), hat(15, 11), CONFIG)
    (setup,) = texts(good)
    assert setup.startswith("✅ SLT usage alerts running")
    assert "read_failure" not in good.state
