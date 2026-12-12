"""Message text, as pure functions: data in, text out. No I/O and no decisions.

Formats are defined in specs/message-formats.md; change that file first.
"""

import math

from slt_alert.slt import ADDON_PREFIX

NO_BUCKETS = "No data buckets reported by MySLT."
MAIN_MISSING = "Main: not reported this time"

# (lowest % used, emoji), highest band first. Fixed, not tied to the thresholds.
_BANDS = ((100, "⛔"), (90, "🔴"), (75, "🟠"), (50, "🟡"), (0, "🟢"))

DETAILS_MISSING = " · details not available"   # the add-ons total, shown when the list failed

# How each kind of bucket is measured for warnings (requirements D5): % used or GB left.
# Kind "addons" covers every "addon:<name>" bucket (Phase 3b D7).
PCT, GB_LEFT = "pct", "gb_left"
MEASURES = {"main": PCT, "extra_gb": GB_LEFT, "addons": PCT}
THRESHOLD_KEYS = {"main": "main", "extra_gb": "extra_gb_left", "addons": "addons"}


def kind(key):
    """'addons' for any named add-on, else the key itself."""
    return "addons" if key.startswith(ADDON_PREFIX) else key


def is_addon(key):
    return key.startswith(ADDON_PREFIX)


def emoji(pct):
    """Status emoji for a whole-number % used."""
    return next(mark for low, mark in _BANDS if pct >= low)


def gb_emoji(point):
    """Emoji for a GB-left warning point: 0 ⛔, ≤2 🔴, ≤5 🟠, else 🟡."""
    if point <= 0:
        return "⛔"
    if point <= 2:
        return "🔴"
    if point <= 5:
        return "🟠"
    return "🟡"


def pct(bucket):
    """% used, rounded down, capped at 100; 100 only when nothing is left."""
    value = min(math.floor(round(bucket.pct_used, 6)), 100)  # round() absorbs float noise
    return min(value, 99) if bucket.remaining_gb > 0 else value


def gb(value):
    """GB rounded once to 1 decimal; the same value is shown and compared (D9)."""
    return round(value, 1)


def gb_left(bucket):
    """Remaining GB with 1 decimal; '<0.1' while a sliver is left."""
    left = bucket.remaining_gb
    if 0 < left < 0.05:
        return "<0.1"
    return f"{gb(left):.1f}"


def gb_limit(limit_gb):
    """A limit with trailing zeros dropped: 40.0 -> '40', 1.70 -> '1.7'."""
    return f"{limit_gb:.2f}".rstrip("0").rstrip(".")


def points_for(key, config):
    """(measure, points) for a bucket key, or (None, []) if it never alerts.

    Bonus and the add-ons total (shown only when the list failed, Phase 3b D6) never alert.
    """
    if key == "addons" or kind(key) not in MEASURES:
        return None, []
    k = kind(key)
    return MEASURES[k], list(config["thresholds"][THRESHOLD_KEYS[k]])


def crossed(bucket, measure, points):
    """The warning points this bucket is past, most serious last (D9)."""
    if measure == PCT:
        used = pct(bucket)
        return sorted(p for p in points if used >= p)
    raw = bucket.remaining_gb
    left = gb(raw)
    return sorted((p for p in points if (raw <= 0 if p == 0 else left < p)), reverse=True)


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


def renews_suffix(bucket, today):
    """' · renews in 6 days (18 Dec)', 'tomorrow', 'today'; '' without a date (Phase 3b D11)."""
    renews = getattr(bucket, "renews", None)
    if renews is None or today is None:
        return ""
    n = (renews - today).days
    when = "today" if n <= 0 else "tomorrow" if n == 1 else f"in {n} days"
    return f" · renews {when} ({short_date(renews)})"


def age_suffix(when, today):
    """' · as of 11:00', or ' · as of 11 Dec, 23:00' on another day; '' when not given (D15)."""
    if when is None:
        return ""
    if when.date() == today:
        return f" · as of {when:%H:%M}"
    return f" · as of {short_date(when)}, {when:%H:%M}"


def _join(items):
    """'75, 90 and 100'."""
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def bucket_line(bucket, today=None):
    """'🟡 Main: 37.6 of 100 GB left (62% used)', plus the renewal suffix for an add-on."""
    p = pct(bucket)
    return (f"{emoji(p)} {bucket.label}: {gb_left(bucket)} of {gb_limit(bucket.limit_gb)} GB left "
            f"({p}% used)" + renews_suffix(bucket, today))


def gb_line(bucket, points):
    """'🟡 Extra GB: 6.3 GB left', emoji from the most serious crossed point."""
    past = crossed(bucket, GB_LEFT, points)
    mark = gb_emoji(past[-1]) if past else "🟢"
    return f"{mark} {bucket.label}: {gb_left(bucket)} GB left"


def cycle_line(cycle_end, today):
    if cycle_end is None:
        return "Cycle end date not reported"
    return f"Cycle ends {short_date(cycle_end)} ({days(cycle_end, today)})"


def _by_key(usage):
    return {bucket.key: bucket for bucket in usage.buckets}


def bucket_block(usage, config, today=None):
    """Bucket lines in config order: Extra GB by GB left, Bonus hidden at 0, Main if missing.

    "addons" stands for every named add-on, in list order; the add-ons total appears only when
    the list could not be read (Phase 3b D1, D6).
    """
    if not usage.buckets:
        return [NO_BUCKETS]
    by_key = _by_key(usage)
    lines = []
    for key in config["buckets"]:
        if key == "addons":
            lines += [bucket_line(b, today) for b in usage.buckets if is_addon(b.key)]
            if "addons" in by_key:
                lines.append(bucket_line(by_key["addons"]) + DETAILS_MISSING)
            continue
        bucket = by_key.get(key)
        if bucket is None:
            if key == "main":
                lines.append(MAIN_MISSING)
        elif key == "bonus" and bucket.remaining_gb <= 0:
            continue
        elif MEASURES.get(key) == GB_LEFT:
            lines.append(gb_line(bucket, points_for(key, config)[1]))
        else:
            lines.append(bucket_line(bucket))
    return lines or [NO_BUCKETS]


def internet_left(usage, config):
    """'Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)', or None without Main (D12)."""
    by_key = _by_key(usage)
    main = by_key.get("main") if "main" in config["buckets"] else None
    if main is None:
        return None
    extra = by_key.get("extra_gb") if "extra_gb" in config["buckets"] else None
    main_left = gb(main.remaining_gb)
    if extra is None:
        return f"Internet left: {main_left:.1f} GB (Main)"
    extra_left = gb(extra.remaining_gb)
    return (f"Internet left: {main_left + extra_left:.1f} GB "
            f"(Main {main_left:.1f} + Extra GB {extra_left:.1f})")


def _cycle_part(cycle_end, today):
    return f" Cycle ends {short_date(cycle_end)} ({days(cycle_end, today)})." if cycle_end else ""


def _until(cycle_end):
    return f"until {short_date(cycle_end)}" if cycle_end else "until the cycle resets"


def _passed_line(measure, passed):
    if len(passed) < 2:
        return None
    if measure == PCT:
        return f"Passed {_join(passed)}% since the last check."
    return f"Passed {_join(gb_limit(p) for p in passed)} GB left since the last check."


def _main_next(main, point, extra, cycle_end, today):
    has_extra = extra is not None and extra.remaining_gb > 0
    cycle = _cycle_part(cycle_end, today)
    if point >= 100:
        if has_extra:
            return f"Now using Extra GB: {gb_left(extra)} GB left before slowdown.{cycle}"
        return f"Internet slowed {_until(cycle_end)}, or buy Extra GB."
    left = f"{gb_left(main)} of {gb_limit(main.limit_gb)} GB left"
    if has_extra:
        return f"{left} · then Extra GB ({gb_left(extra)} GB).{cycle}"
    return f"{left}. Internet slows when Main runs out.{cycle}"


def _extra_next(point, main, cycle_end):
    if main is None:
        return None
    if main.remaining_gb > 0:
        return f"Main still has {gb_left(main)} GB left."
    if point == 0:
        return f"Internet slowed {_until(cycle_end)}, or buy a pack."
    return "Internet slows when it runs out."


def alert(key, bucket, passed, usage, today, as_of=None):
    """One alert for a bucket that crossed the points in `passed` since the last check (D7, D10).

    as_of: when SLT measured the numbers, only if that is old enough to mention (rules decide).
    """
    measure = MEASURES[kind(key)]
    point = passed[-1]  # most serious
    by_key = _by_key(usage)
    if measure == PCT:
        head = (f"⛔ {bucket.label} used up" if point >= 100
                else f"{emoji(point)} {bucket.label} passed {point}% used")
        if key == "main":
            after = _main_next(bucket, point, by_key.get("extra_gb"), usage.cycle_end, today)
        elif point >= 100:
            after = "Only add-on apps are affected; normal internet continues."
        else:
            after = f"{gb_left(bucket)} of {gb_limit(bucket.limit_gb)} GB left. Only add-on apps are affected."
    else:
        head = (f"⛔ {bucket.label} used up" if point == 0
                else f"{gb_emoji(point)} {bucket.label}: {gb_left(bucket)} GB left (below {gb_limit(point)} GB)")
        after = _extra_next(point, by_key.get("main"), usage.cycle_end)
    lines = [head + renews_suffix(bucket, today) + age_suffix(as_of, today),
             _passed_line(measure, passed), after]
    return "\n".join(line for line in lines if line)


def addons_failing(since):
    """'⚠️ Can't read add-on details' (message-formats §7). since: local datetime (3b D10)."""
    return ("⚠️ Can't read add-on details\n"
            f"Failing since {day_date(since)}, {since:%H:%M}.\n"
            "Add-ons show the total only; Main and Extra GB alerts continue.")


FAILURE_REASONS = {"login": "login rejected", "gateway": "MySLT gateway error",
                   "timeout": "timeout", "unexpected": "unexpected response"}


def failure_reason(kind):
    """A failure kind from slt.py in words (message-formats §5, Phase 4 D4)."""
    return FAILURE_REASONS.get(kind, FAILURE_REASONS["unexpected"])


def health(last_ok, now, kind):
    """'⚠️ Can't read SLT usage' (message-formats §5). last_ok: local datetime or None."""
    if last_ok is None:
        since = "No successful read since setup."
    else:
        hours = int((now - last_ok).total_seconds() // 3600)
        since = f"No successful read for {hours} h (last: {day_date(last_ok)}, {last_ok:%H:%M})."
    return ("⚠️ Can't read SLT usage\n"
            f"{since}\n"
            f"Last error: {failure_reason(kind)}.\n"
            "Checks continue every hour.")


def read_failed(kind):
    """'Read failed: login rejected': the healthchecks.io /log body (Phase 4 D8)."""
    return f"Read failed: {failure_reason(kind)}"


def run_report(usage, config, sent, kind=None):
    """One line for the Actions run page, never sent (message-formats "Run report", Phase 4 D11).

    usage None means the read failed with `kind`.
    """
    count = "1 message" if sent == 1 else f"{sent} messages"
    if usage is None:
        return f"{read_failed(kind)} · sent {count}"
    by_key = _by_key(usage)
    parts = []
    for key in config["buckets"]:
        if key == "main" and "main" in by_key:
            parts.append(f"Main {pct(by_key['main'])}% used")
        elif key == "extra_gb" and "extra_gb" in by_key:
            parts.append(f"Extra GB {gb_left(by_key['extra_gb'])} GB left")
        elif key == "addons":
            parts += [f"{b.label} {pct(b)}% used" for b in usage.buckets
                      if is_addon(b.key) or b.key == "addons"]
    return " · ".join(parts + [f"sent {count}"])


def new_month(cycle_end, today):
    """'🔄 New billing cycle: ends 31 Jan (31 days). Alerts start again.' (message-formats §4)."""
    if cycle_end is None:
        return "🔄 New billing cycle. Alerts start again."
    return f"🔄 New billing cycle: ends {short_date(cycle_end)} ({days(cycle_end, today)}). Alerts start again."


def _points_text(key, config):
    measure, points = MEASURES[key], config["thresholds"][THRESHOLD_KEYS[key]]
    label = {"main": "Main", "extra_gb": "Extra GB", "addons": "Add-ons"}[key]
    if measure == PCT:
        return f"{label} alerts at {', '.join(str(p) for p in points)}% used."
    return f"{label} alerts at {', '.join(gb_limit(p) for p in points)} GB left."


def _passed_item(bucket, point):
    if MEASURES[kind(bucket.key)] == PCT:
        return f"{bucket.label} {point}%"
    return f"{bucket.label} used up" if point == 0 else f"{bucket.label} below {gb_limit(point)} GB"


def setup(usage, today, config, passed, as_of=None):
    """First-run 'set up' message (message-formats §6). passed: [(bucket, most serious point)]."""
    sentences = [_points_text(key, config) for key in config["buckets"] if key in MEASURES]
    intro = f"Summary every morning after {config['summary']['after']}."
    lines = [
        "✅ SLT usage alerts running" + age_suffix(as_of, today),
        "Tracking started (first run, or saved state was lost).",
        " ".join([intro, *sentences[:1]]),
    ]
    if sentences[1:]:
        lines.append(" ".join(sentences[1:]))
    lines += ["", cycle_line(usage.cycle_end, today), *bucket_block(usage, config, today)]
    total = internet_left(usage, config)
    if total:
        lines += ["", total]
    if passed:
        if not total:
            lines.append("")
        lines.append("Already passed (no alerts): "
                     + ", ".join(_passed_item(b, p) for b, p in passed) + ".")
    return "\n".join(lines)


def _day_count(n):
    return "1 day" if n == 1 else f"{n} days"


def forecast_line(fc, cycle_end):
    """The summary's last line, from a rules.Forecast (message-formats §1, forecast table)."""
    if fc.kind == "no_main":
        return "📈 No forecast: Main quota not reported."
    if fc.kind == "no_end":
        return "📈 No forecast: cycle end date not reported."
    if fc.kind == "used_up":
        if fc.days_before <= 0:
            return "⛔ Main is used up; it resets today."
        return f"⛔ Main is used up, {_day_count(fc.days_before)} before reset."
    if fc.kind == "too_early":
        return "📈 Too early to forecast (first day of the cycle)."
    if fc.kind == "lasts":
        return f"📈 On track: at {fc.rate:.1f} GB/day, Main lasts until reset ({short_date(cycle_end)})."
    return (f"⚠️ At {fc.rate:.1f} GB/day, Main runs out around {short_date(fc.run_out)}, "
            f"{_day_count(fc.days_before)} before reset.")


def summary(usage, today, config, as_of=None, fc=None):
    """Morning summary (message-formats §1). fc: the rules.Forecast for the last line."""
    lines = [
        f"📊 SLT data · {day_date(today)}" + age_suffix(as_of, today),
        cycle_line(usage.cycle_end, today),
        "",
        *bucket_block(usage, config, today),
    ]
    total = internet_left(usage, config)
    if total:
        lines += ["", total]
    if fc is not None and usage.buckets:
        if not total:
            lines.append("")
        lines.append(forecast_line(fc, usage.cycle_end))
    return "\n".join(lines)
