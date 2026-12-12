import copy
import json
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

import pytest

from slt_alert import slt
from slt_alert.slt import Bucket

REAL = json.loads((Path(__file__).parent / "fixtures" / "usage_real.json").read_text())
DUMP_DAY = date(2026, 12, 6)


def real():
    return copy.deepcopy(REAL)


def by_key(usage):
    return {b.key: b for b in usage.buckets}


# --- Bucket ----------------------------------------------------------------

def test_bucket_derived_values():
    b = Bucket("main", "Main", 40.0, 11.9)
    assert b.remaining_gb == pytest.approx(28.1)
    assert b.pct_used == pytest.approx(29.75)


def test_bucket_remaining_clamps_at_zero():
    b = Bucket("bonus", "Bonus", 1.7, 1.9)
    assert b.remaining_gb == 0
    assert b.pct_used == pytest.approx(111.76, abs=0.01)


# --- the real account --------------------------------------------------------

def test_real_dump_matches_the_myslt_app():
    # Checked against the MySLT web app on 2026-12-06 20:09 (dump taken 20:06):
    # Standard 11.9 of 40.0, Extra GB 73.7 of 80.0, Bonus 1.7 of 1.7, cycle valid till 31-Dec.
    # Add-ons: the app showed 13.3 used, the API 13.4; the app figure lags, so the API value is used.
    usage = slt.parse(real(), DUMP_DAY)
    assert usage.buckets == [
        Bucket("main", "Main", 40.0, 11.9),
        Bucket("extra_gb", "Extra GB", 80.0, 73.7),
        Bucket("addons", "Add-ons", 20.0, 13.4),
        Bucket("bonus", "Bonus", 1.7, 1.7),
    ]
    assert usage.expiry == "31-Dec"
    assert usage.cycle_end == date(2026, 12, 31)


def test_no_night_bucket_and_free_data_skipped():
    keys = [b.key for b in slt.parse(real(), DUMP_DAY).buckets]
    assert "night" not in keys
    assert "free" not in keys  # free_data_summary has limit 0.0


# --- main source (D16) --------------------------------------------------------

def test_no_main_without_standard_line():
    # Phase 3a D16: never fall back to the 100 GB package total.
    data = real()
    details = data["dataBundle"]["my_package_info"]["usageDetails"]
    details[:] = [d for d in details if d["name"] != "Standard"]
    usage = slt.parse(data, DUMP_DAY)
    assert "main" not in by_key(usage)
    assert usage.expiry == "31-Dec"  # the Total line still carries the cycle end


def test_no_main_when_package_info_is_null():
    data = real()
    data["dataBundle"]["my_package_info"] = None
    usage = slt.parse(data, DUMP_DAY)
    assert "main" not in by_key(usage)
    assert usage.expiry is None and usage.cycle_end is None


# --- reported_time (Phase 3a D15) ----------------------------------------------

def test_reported_at_from_usage_format():
    usage = slt.parse(real(), DUMP_DAY)
    assert usage.reported_at == datetime(2026, 12, 6, 20, 6, tzinfo=ZoneInfo("Asia/Colombo"))


def test_reported_at_from_iso_format():
    data = real()
    data["dataBundle"]["reported_time"] = "2026-12-12T07:53:00"
    assert slt.parse(data, DUMP_DAY).reported_at == datetime(2026, 12, 12, 7, 53,
                                                             tzinfo=ZoneInfo("Asia/Colombo"))


@pytest.mark.parametrize("value", [None, "", "yesterday", 42])
def test_reported_at_unreadable_is_none(value):
    data = real()
    data["dataBundle"]["reported_time"] = value
    data["dataBundle"]["my_package_info"]["reported_time"] = value
    assert slt.parse(data, DUMP_DAY).reported_at is None


def test_standard_line_name_match_ignores_case_and_spaces():
    data = real()
    data["dataBundle"]["my_package_info"]["usageDetails"][0]["name"] = "  standard "
    assert by_key(slt.parse(data, DUMP_DAY))["main"].limit_gb == 40.0


# --- units and values (D13) ---------------------------------------------------

def test_mb_is_converted_to_gb():
    data = real()
    data["dataBundle"]["vas_data_summary"] = {"limit": "2048", "used": "512.0", "volume_unit": "MB"}
    assert by_key(slt.parse(data, DUMP_DAY))["addons"] == Bucket("addons", "Add-ons", 2.0, 0.5)


def test_unknown_unit_fails_loudly():
    data = real()
    data["dataBundle"]["vas_data_summary"]["volume_unit"] = "KB"
    with pytest.raises(slt.SltError, match="Unknown volume_unit 'KB' in vas_data_summary"):
        slt.parse(data, DUMP_DAY)


@pytest.mark.parametrize("value", ["abc", None, ""])
def test_non_numeric_volume_fails(value):
    data = real()
    data["dataBundle"]["extra_gb_data_summary"]["used"] = value
    with pytest.raises(slt.SltError, match="extra_gb_data_summary"):
        slt.parse(data, DUMP_DAY)


# --- skipped buckets (D14) ----------------------------------------------------

def test_null_and_zero_limit_buckets_are_skipped():
    data = real()
    data["dataBundle"]["bonus_data_summary"] = None
    data["dataBundle"]["extra_gb_data_summary"]["limit"] = "0.0"
    assert [b.key for b in slt.parse(data, DUMP_DAY).buckets] == ["main", "addons"]


def test_missing_data_bundle_fails():
    data = real()
    data["dataBundle"] = None
    with pytest.raises(slt.SltError, match="dataBundle"):
        slt.parse(data, DUMP_DAY)


# --- cycle end (D15) ----------------------------------------------------------

def with_expiry(value):
    data = real()
    for line in data["dataBundle"]["my_package_info"]["usageDetails"]:
        line["expiry_date"] = value
    return data


@pytest.mark.parametrize("expiry, today, expected", [
    ("31-Dec", date(2026, 12, 6), date(2026, 12, 31)),
    ("05-Jan", date(2026, 12, 20), date(2027, 1, 5)),   # rollover into next year
    ("31-Dec", date(2027, 1, 1), date(2026, 12, 31)),   # stale reading just after the reset
    ("29-Feb", date(2028, 2, 10), date(2028, 2, 29)),   # leap day
])
def test_cycle_end_year_is_the_closest_to_today(expiry, today, expected):
    usage = slt.parse(with_expiry(expiry), today)
    assert usage.expiry == expiry
    assert usage.cycle_end == expected


@pytest.mark.parametrize("value", [None, ""])
def test_missing_expiry_gives_none(value):
    usage = slt.parse(with_expiry(value), DUMP_DAY)
    assert usage.expiry is None and usage.cycle_end is None


def test_unreadable_expiry_fails():
    with pytest.raises(slt.SltError, match="expiry_date"):
        slt.parse(with_expiry("someday"), DUMP_DAY)


# --- add-ons by name (Phase 3b D1, D2, D5) ----------------------------------

ADDONS_REAL = json.loads((Path(__file__).parent / "fixtures" / "addons_real.json").read_text())
ADDONS_DAY = date(2026, 12, 12)
YOUTH = "Youth Add-on (7 days)"


def addons_reply(*lines):
    return {"isSuccess": True, "dataBundle": {"usageDetails": list(lines)}}


def addon_line(name=YOUTH, limit="20.0", used="3.6", expiry="18-Dec", unit="GB"):
    return {"name": name, "limit": limit, "used": used, "volume_unit": unit, "expiry_date": expiry}


def test_parse_addons_real_reply():
    assert slt.parse_addons(copy.deepcopy(ADDONS_REAL), ADDONS_DAY) == [
        Bucket(f"addon:{YOUTH}", YOUTH, 20.0, 3.6, renews=date(2026, 12, 18)),
    ]


def test_parse_addons_converts_mb_and_skips_null_and_zero_limit():
    reply = addons_reply(addon_line(name="Video", limit="2048", used="512", unit="MB"),
                         addon_line(name="Zero", limit="0.0"),
                         addon_line(name="Null", limit=None, used=None) | {"volume_unit": "GB"})
    reply["dataBundle"]["usageDetails"][2] = None
    assert slt.parse_addons(reply, ADDONS_DAY) == [
        Bucket("addon:Video", "Video", 2.0, 0.5, renews=date(2026, 12, 18)),
    ]


@pytest.mark.parametrize("details", [[], None])
def test_parse_addons_empty_list(details):
    assert slt.parse_addons({"isSuccess": True, "dataBundle": {"usageDetails": details}},
                            ADDONS_DAY) == []


def test_parse_addons_trims_the_name():
    [bucket] = slt.parse_addons(addons_reply(addon_line(name=f"  {YOUTH} ")), ADDONS_DAY)
    assert (bucket.key, bucket.label) == (f"addon:{YOUTH}", YOUTH)


def test_same_name_add_ons_are_separate_lines_ordered_by_renewal():
    reply = addons_reply(addon_line(expiry="21-Dec", used="1.0"),
                         addon_line(name="Gaming", expiry="20-Dec"),
                         addon_line(expiry=None, used="2.0"),
                         addon_line(expiry="18-Dec", used="9.0"))
    buckets = slt.parse_addons(reply, ADDONS_DAY)
    assert [(b.key, b.label, b.used_gb, b.renews) for b in buckets] == [
        (f"addon:{YOUTH}", YOUTH, 9.0, date(2026, 12, 18)),
        (f"addon:{YOUTH} #2", f"{YOUTH} #2", 1.0, date(2026, 12, 21)),
        (f"addon:{YOUTH} #3", f"{YOUTH} #3", 2.0, None),
        ("addon:Gaming", "Gaming", 3.6, date(2026, 12, 20)),
    ]


@pytest.mark.parametrize("expiry, today, renews", [
    ("18-Dec", date(2026, 12, 12), date(2026, 12, 18)),
    ("18-Dec", date(2026, 12, 18), date(2026, 12, 18)),     # today counts
    ("18-Dec", date(2026, 12, 19), date(2027, 12, 18)),     # next on or after today (D5)
    ("01-Jan", date(2026, 12, 28), date(2027, 1, 1)),
    ("31-Feb", date(2026, 12, 12), None),
    ("soon", date(2026, 12, 12), None),
    ("", date(2026, 12, 12), None),
    (None, date(2026, 12, 12), None),
])
def test_parse_addons_renewal_year(expiry, today, renews):
    [bucket] = slt.parse_addons(addons_reply(addon_line(expiry=expiry)), today)
    assert bucket.renews == renews


@pytest.mark.parametrize("reply", [
    {"isSuccess": True},
    {"isSuccess": True, "dataBundle": None},
    {"isSuccess": True, "dataBundle": {"usageDetails": "nope"}},
    addons_reply(addon_line(used="lots")),
    addons_reply(addon_line(unit="TB")),
    [],
])
def test_parse_addons_bad_reply_raises(reply):
    with pytest.raises(slt.SltError):
        slt.parse_addons(reply, ADDONS_DAY)


def test_with_addons_replaces_the_total_in_its_place():
    usage = slt.parse(real(), DUMP_DAY)
    named = [Bucket(f"addon:{YOUTH}", YOUTH, 20.0, 13.4, renews=date(2026, 12, 12)),
             Bucket("addon:Gaming", "Gaming", 5.0, 1.0)]
    merged = slt.with_addons(usage, named)
    assert [b.key for b in merged.buckets] == ["main", "extra_gb", f"addon:{YOUTH}", "addon:Gaming", "bonus"]
    assert merged.addons_failed is False
    assert (merged.expiry, merged.cycle_end, merged.reported_at) == (
        usage.expiry, usage.cycle_end, usage.reported_at)


def test_with_addons_without_a_total_appends_and_empty_list_drops_it():
    usage = slt.parse(real(), DUMP_DAY)
    assert [b.key for b in slt.with_addons(usage, []).buckets] == ["main", "extra_gb", "bonus"]
    no_total = slt.Usage([b for b in usage.buckets if b.key != "addons"], usage.expiry, usage.cycle_end)
    one = [Bucket("addon:Gaming", "Gaming", 5.0, 1.0)]
    assert [b.key for b in slt.with_addons(no_total, one).buckets] == ["main", "extra_gb", "bonus", "addon:Gaming"]


def test_usage_addons_failed_defaults_false_and_bucket_renews_none():
    usage = slt.parse(real(), DUMP_DAY)
    assert usage.addons_failed is False
    assert all(b.renews is None for b in usage.buckets)
