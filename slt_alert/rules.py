"""All decisions, as pure functions: state + usage + now -> messages and new state.

Decisions are numbered as in specs/2026-12-12-phase-3a-rules/requirements.md; "3b D…" and
"Phase 4 D…" refer to those phases' requirements.
"""

import calendar
import copy
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from slt_alert import messages

DEFAULT_FAILURE_HOURS = 24          # 3b D10, Phase 4 D2: health.alert_after_hours when not set
STALE_AFTER = timedelta(hours=2)   # D15: mention the data's age past this
NEW_MONTH_WAIT = timedelta(hours=6)   # D13: accept a new date even if used never dropped
USED_DROP = 0.01                       # GB; ignores float noise


@dataclass(frozen=True)
class Step:
    """One message and the state to save once it has been delivered (D19)."""
    text: str
    state: dict


@dataclass(frozen=True)
class Result:
    steps: list
    state: dict   # final state: the last step's, or the silent updates alone


@dataclass(frozen=True)
class Forecast:
    """Main's run-out forecast (D14). kind: no_main, no_end, used_up, too_early, lasts, runs_out."""
    kind: str
    rate: float | None = None          # GB/day
    run_out: date | None = None
    days_before: int | None = None     # days from run-out (or today, if used up) to the reset


def cycle_start(cycle_end):
    """One calendar month before the cycle end, day clamped: 31 Dec -> 30 Nov, 31 Mar -> 28 Feb."""
    year, month = (cycle_end.year, cycle_end.month - 1) if cycle_end.month > 1 else (cycle_end.year - 1, 12)
    return date(year, month, min(cycle_end.day, calendar.monthrange(year, month)[1]))


def forecast(usage, today):
    """When Main runs out at its average daily use so far this cycle (D14)."""
    main = next((b for b in usage.buckets if b.key == "main"), None)
    if main is None:
        return Forecast("no_main")
    end = usage.cycle_end
    if end is None:
        return Forecast("no_end")
    if main.remaining_gb <= 0:
        return Forecast("used_up", days_before=max((end - today).days, 0))
    elapsed = (today - cycle_start(end)).days
    if elapsed < 1:
        return Forecast("too_early")
    if main.used_gb <= 0:
        return Forecast("lasts", rate=0.0)
    rate = main.used_gb / elapsed
    run_out = today + timedelta(days=math.floor(main.remaining_gb / rate))
    if run_out >= end:
        return Forecast("lasts", rate=rate)
    return Forecast("runs_out", rate=rate, run_out=run_out, days_before=(end - run_out).days)


def level(bucket, measure, points):
    """How many warning points the bucket is past (D6, D9)."""
    return len(messages.crossed(bucket, measure, points))


def _stale(usage, local_now):
    """When SLT measured the numbers, if that is more than STALE_AFTER ago (D15)."""
    when = usage.reported_at
    if when is None or local_now - when <= STALE_AFTER:
        return None
    return when.astimezone(local_now.tzinfo)


def _tracked(usage, config):
    """{key: bucket} for the buckets in config, and the alerting keys in display order.

    "addons" in config stands for every named add-on in the reply (Phase 3b D1).
    """
    wanted = config["buckets"]
    by_key = {b.key: b for b in usage.buckets
              if b.key in wanted or (messages.is_addon(b.key) and "addons" in wanted)}
    alerting = []
    for key in wanted:
        if key == "addons":
            alerting += [b.key for b in usage.buckets if messages.is_addon(b.key)]
        elif messages.points_for(key, config)[0]:
            alerting.append(key)
    return by_key, alerting


def _baseline(usage, local_now, config, as_of):
    """First run or lost state: record where everything is; send only the set-up message (D11)."""
    by_key, alerting = _tracked(usage, config)
    levels, passed = {}, []
    for key in alerting:
        bucket = by_key.get(key)
        if bucket is None:
            continue
        measure, points = messages.points_for(key, config)
        past = messages.crossed(bucket, measure, points)
        levels[key] = len(past)
        if past:
            passed.append((bucket, past[-1]))
    state = {"cycle": usage.expiry, "pending_cycle": None, "levels": levels,
             "last_ok": local_now.isoformat()}
    _addons_failure(state, usage, local_now, config)
    if "main" in by_key:
        state["main_used"] = by_key["main"].used_gb
    today = local_now.date()
    if local_now.time() >= _summary_time(config):
        state["last_summary"] = today.isoformat()
    text = messages.setup(usage, today, config, passed, as_of=as_of)
    return Result([Step(text, state)], state)


def _new_month(base, usage, main, local_now):
    """True when a new month starts (D13). May record or clear base["pending_cycle"].

    A new month needs Main's end date to change AND Main used to drop; if only the date changed,
    wait, and accept anyway NEW_MONTH_WAIT after the new date was first seen.
    """
    expiry, stored = usage.expiry, base.get("cycle")
    if expiry is None:
        return False
    if stored is None:
        base["cycle"] = expiry          # first time the end date is known: nothing to compare
        return False
    if expiry == stored:
        base["pending_cycle"] = None
        return False
    if main is None:
        return False                    # can't see whether used dropped; decide next check
    previous = base.get("main_used")
    if previous is not None and main.used_gb < previous - USED_DROP:
        return True
    pending = base.get("pending_cycle") or {}
    if pending.get("expiry") == expiry:
        return local_now - datetime.fromisoformat(pending["since"]) >= NEW_MONTH_WAIT
    base["pending_cycle"] = {"expiry": expiry, "since": local_now.isoformat()}
    return False


def _addons_failure(base, usage, local_now, config):
    """Track a failing add-ons list in base["addons_failure"]; True when the warning is due (3b D10).

    The warning is due once the list has failed for health.alert_after_hours, then again at most
    once per that many hours. A successful read clears the record silently.
    """
    if not usage.addons_failed or "addons" not in config["buckets"]:
        base.pop("addons_failure", None)
        return False
    failure = base.get("addons_failure")
    if not failure:
        base["addons_failure"] = {"since": local_now.isoformat(), "warned": None}
        return False
    wait = _failure_wait(config)
    if local_now - datetime.fromisoformat(failure["since"]) < wait:
        return False
    warned = failure.get("warned")
    return warned is None or local_now - datetime.fromisoformat(warned) >= wait


def _failure_wait(config):
    hours = (config.get("health") or {}).get("alert_after_hours", DEFAULT_FAILURE_HOURS)
    return timedelta(hours=hours)


def read_failed(state, now, config, kind):
    """A check whose MySLT read failed: track it, and send the health alert when due (Phase 4 D2).

    Due once the last good read (or, with none, the first failed check) is health.alert_after_hours
    old, then again at most once per that many hours. Pure: `state` is never modified.
    """
    local_now = now.astimezone(ZoneInfo(config["timezone"]))
    base = copy.deepcopy(state)
    failure = base.get("read_failure")
    if not failure:
        base["read_failure"] = {"since": local_now.isoformat(), "warned": None}
        return Result([], base)
    wait = _failure_wait(config)
    last_ok = datetime.fromisoformat(base["last_ok"]) if base.get("last_ok") else None
    start = last_ok or datetime.fromisoformat(failure["since"])
    warned = failure.get("warned")
    due = local_now - start >= wait and (
        warned is None or local_now - datetime.fromisoformat(warned) >= wait)
    if not due:
        return Result([], base)
    base["read_failure"]["warned"] = local_now.isoformat()
    last_ok = last_ok.astimezone(local_now.tzinfo) if last_ok else None
    return Result([Step(messages.health(last_ok, local_now, kind), base)], base)


def _summary_time(config):
    hours, minutes = config["summary"]["after"].split(":")
    return time(int(hours), int(minutes))


def run(state, usage, now, config, force_summary=False):
    """Decide this check's messages. Pure: `state` is never modified (D19)."""
    local_now = now.astimezone(ZoneInfo(config["timezone"]))
    today = local_now.date()
    as_of = _stale(usage, local_now)
    if "levels" not in state:      # first run or lost state; may hold a read_failure (Phase 4 D5)
        return _baseline(usage, local_now, config, as_of)

    by_key, alerting = _tracked(usage, config)
    base = copy.deepcopy(state)
    base["last_ok"] = local_now.isoformat()   # Phase 4 D3; no recovery message
    base.pop("read_failure", None)
    new_month = _new_month(base, usage, by_key.get("main"), local_now)
    levels = dict(base.get("levels") or {})
    if new_month:
        levels["main"] = 0   # Main's warnings start again (D13)

    # Warnings (D6, D7): compare each bucket's level with the stored one.
    alerts = []   # (key, new level, text)
    for key in alerting:
        bucket = by_key.get(key)
        if bucket is None:
            if key != "main":          # Main is kept when not reported (D16)
                levels.pop(key, None)
            continue
        measure, points = messages.points_for(key, config)
        past = messages.crossed(bucket, measure, points)
        old = levels.get(key, 0)
        if len(past) > old:
            text = messages.alert(key, bucket, past[old:], usage, today, as_of=as_of)
            alerts.append((key, len(past), text))
            levels.setdefault(key, old)
        else:
            levels[key] = len(past)   # same, or lower: any rise counts, re-armed silently

    levels.pop("addons", None)   # Phase 3a's one add-ons total: no migration (3b D9)
    if not usage.addons_failed:  # a failed read is not "unsubscribed": levels kept (3b D6)
        for key in [k for k in levels if messages.is_addon(k) and k not in by_key]:
            levels.pop(key)      # an add-on gone from the list is forgotten (3b D4)
    base["levels"] = levels
    failure_due = _addons_failure(base, usage, local_now, config)
    if "main" in by_key:
        base["main_used"] = by_key["main"].used_gb

    steps, current = [], base
    if new_month:
        current = copy.deepcopy(current)
        current["cycle"] = usage.expiry
        current["pending_cycle"] = None
        current["levels"]["main"] = 0
        steps.append(Step(messages.new_month(usage.cycle_end, today), current))
    for key, new_level, text in alerts:
        current = copy.deepcopy(current)
        current["levels"][key] = new_level
        steps.append(Step(text, current))
    if failure_due:
        current = copy.deepcopy(current)
        current["addons_failure"]["warned"] = local_now.isoformat()
        since = datetime.fromisoformat(current["addons_failure"]["since"]).astimezone(local_now.tzinfo)
        steps.append(Step(messages.addons_failing(since), current))

    # Morning summary, last (D12).
    after_time = local_now.time() >= _summary_time(config)
    if force_summary or (after_time and base.get("last_summary") != today.isoformat()):
        current = copy.deepcopy(current)
        current["last_summary"] = today.isoformat()
        steps.append(Step(messages.summary(usage, today, config, as_of=as_of,
                                            fc=forecast(usage, today)), current))
    return Result(steps, current)
