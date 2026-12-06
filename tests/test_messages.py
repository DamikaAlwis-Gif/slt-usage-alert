import json
from datetime import date
from pathlib import Path

import pytest

from slt_alert import messages, slt
from slt_alert.slt import Bucket, Usage

REAL = json.loads((Path(__file__).parent / "fixtures" / "usage_real.json").read_text())
DUMP_DAY = date(2026, 12, 6)
ORDER = ["main", "night", "extra_gb", "addons", "bonus"]

# The example in specs/2026-12-06-phase-2-notify/requirements.md.
REAL_SUMMARY = """\
📊 SLT data · Sun 6 Dec
Cycle ends 31 Dec (25 days)

🟢 Main: 28.1 of 40 GB left (29% used)
🔴 Extra GB: 6.3 of 80 GB left (92% used)
🟡 Add-ons: 6.6 of 20 GB left (67% used)
⛔ Bonus: 0.0 of 1.7 GB left (100% used)"""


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
    usage = slt.parse(REAL, DUMP_DAY)
    assert messages.summary(usage, DUMP_DAY, ORDER) == REAL_SUMMARY


def test_summary_follows_order_and_leaves_out_unlisted():
    usage = slt.parse(REAL, DUMP_DAY)
    text = messages.summary(usage, DUMP_DAY, ["bonus", "main"])
    assert text.splitlines()[3:] == [
        "⛔ Bonus: 0.0 of 1.7 GB left (100% used)",
        "🟢 Main: 28.1 of 40 GB left (29% used)",
    ]


def test_summary_unknown_cycle_end_has_no_forecast():
    usage = Usage([b(40, 11.9)], None, None)
    assert messages.summary(usage, DUMP_DAY, ORDER) == (
        "📊 SLT data · Sun 6 Dec\n"
        "Cycle end date not reported\n"
        "\n"
        "🟢 Main: 28.1 of 40 GB left (29% used)"
    )


def test_summary_without_buckets():
    usage = Usage([], "31-Dec", date(2026, 12, 31))
    assert messages.summary(usage, DUMP_DAY, ORDER).splitlines()[3:] == [
        "No data buckets reported by MySLT."
    ]


def test_summary_listed_buckets_all_absent_counts_as_none():
    usage = slt.parse(REAL, DUMP_DAY)
    assert messages.summary(usage, DUMP_DAY, ["night"]).splitlines()[3:] == [
        "No data buckets reported by MySLT."
    ]
