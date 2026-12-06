"""Message text, as pure functions: data in, text out. No I/O and no decisions.

Formats are defined in specs/message-formats.md; change that file first.
"""

import math

NO_BUCKETS = "No data buckets reported by MySLT."

# (lowest % used, emoji), highest band first. Fixed, not tied to the thresholds.
_BANDS = ((100, "⛔"), (90, "🔴"), (75, "🟠"), (50, "🟡"), (0, "🟢"))


def emoji(pct):
    """Status emoji for a whole-number % used."""
    return next(mark for low, mark in _BANDS if pct >= low)


def pct(bucket):
    """% used, rounded down, capped at 100; 100 only when nothing is left."""
    value = min(math.floor(round(bucket.pct_used, 6)), 100)  # round() absorbs float noise
    return min(value, 99) if bucket.remaining_gb > 0 else value


def gb_left(bucket):
    """Remaining GB with 1 decimal; '<0.1' while a sliver is left."""
    left = bucket.remaining_gb
    if 0 < left < 0.05:
        return "<0.1"
    return f"{left:.1f}"


def gb_limit(limit_gb):
    """A limit with trailing zeros dropped: 40.0 -> '40', 1.70 -> '1.7'."""
    return f"{limit_gb:.2f}".rstrip("0").rstrip(".")


def days(cycle_end, today):
    """'25 days', '1 day' or 'today' (also for a cycle end already past)."""
    n = (cycle_end - today).days
    if n <= 0:
        return "today"
    return "1 day" if n == 1 else f"{n} days"


def short_date(d):
    return f"{d.day} {d:%b}"


def day_date(d):
    return f"{d:%a} {d.day} {d:%b}"


def bucket_line(bucket):
    """'🟡 Main: 37.6 of 100 GB left (62% used)'."""
    p = pct(bucket)
    return (f"{emoji(p)} {bucket.label}: {gb_left(bucket)} of {gb_limit(bucket.limit_gb)} GB left "
            f"({p}% used)")


def cycle_line(cycle_end, today):
    if cycle_end is None:
        return "Cycle end date not reported"
    return f"Cycle ends {short_date(cycle_end)} ({days(cycle_end, today)})"


def ordered(buckets, order):
    """The buckets whose key is in order, in that order."""
    by_key = {bucket.key: bucket for bucket in buckets}
    return [by_key[key] for key in order if key in by_key]


def bucket_block(buckets, order):
    lines = [bucket_line(bucket) for bucket in ordered(buckets, order)]
    return lines or [NO_BUCKETS]


def summary(usage, today, order):
    """Morning summary (message-formats.md §1). The forecast line arrives with roadmap 3.6."""
    lines = [
        f"📊 SLT data · {day_date(today)}",
        cycle_line(usage.cycle_end, today),
        "",
        *bucket_block(usage.buckets, order),
    ]
    return "\n".join(lines)
