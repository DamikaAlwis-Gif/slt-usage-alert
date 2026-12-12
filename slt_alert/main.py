"""Wiring: load config and env, fetch usage, apply rules, send messages, save state."""

import argparse
import dataclasses
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import yaml

from slt_alert import messages, rules, slt, state, telegram

REQUIRED_VARS = (
    "SLT_USERNAME",
    "SLT_PASSWORD",
    "SLT_SUBSCRIBER_ID",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "SLT_CLIENT_ID",
)

# --dump talks only to MySLT, so it works before the Telegram bot exists.
SLT_REQUIRED_VARS = ("SLT_USERNAME", "SLT_PASSWORD", "SLT_SUBSCRIBER_ID", "SLT_CLIENT_ID")

DEFAULT_ENV_PATH = Path(".env")
DEFAULT_CONFIG_PATH = Path("config.yaml")
DEFAULT_STATE_PATH = Path("state.json")
PING_TIMEOUT = 10  # seconds; one try (Phase 4 D7)


class ConfigError(Exception):
    pass


def load_env(path):
    """Read KEY=VALUE lines from a .env file. A missing file gives an empty dict.

    Supports blank lines, # comments and matching surrounding quotes; nothing else.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    env = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        env[key.strip()] = value
    return env


def require(names, env):
    """Return the names that are missing or blank in env, in the given order."""
    return [name for name in names if not env.get(name, "").strip()]


def load_config(path=DEFAULT_CONFIG_PATH):
    """Read config.yaml into a dict. Raises ConfigError if it is missing or unreadable."""
    try:
        config = yaml.safe_load(Path(path).read_text())
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from None
    if not isinstance(config, dict):
        raise ConfigError(f"{path} is not a mapping")
    for key in ("timezone", "buckets", "thresholds", "summary"):
        if key not in config:
            raise ConfigError(f"{path} has no '{key}'")
    try:
        ZoneInfo(config["timezone"])
    except (ValueError, KeyError):
        raise ConfigError(f"unknown timezone {config['timezone']!r}") from None
    _check_config(config)
    return config


KNOWN_BUCKETS = ("main", "extra_gb", "addons", "bonus")


def _points(config, key, *, low, high, integers):
    """thresholds.<key> must be a non-empty list of numbers within [low, high]."""
    values = (config.get("thresholds") or {}).get(key)
    ok = isinstance(values, list) and values and all(
        isinstance(v, (int, float)) and not isinstance(v, bool)
        and (isinstance(v, int) or not integers) and low <= v <= high
        for v in values)
    if not ok:
        kind = f"whole numbers {low}-{high}" if integers else f"numbers >= {low}"
        raise ConfigError(f"thresholds.{key} must be a non-empty list of {kind}")


def _check_config(config):
    """The values the rules read (Phase 3a D21)."""
    if not isinstance(config["thresholds"], dict):
        raise ConfigError("thresholds must be a mapping")
    _points(config, "main", low=1, high=100, integers=True)
    _points(config, "addons", low=1, high=100, integers=True)
    _points(config, "extra_gb_left", low=0, high=float("inf"), integers=False)
    after = (config.get("summary") or {}).get("after")
    if not (isinstance(after, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", after)):
        raise ConfigError("summary.after must be a time like \"07:00\"")
    buckets = config["buckets"]
    if not (isinstance(buckets, list) and buckets and all(b in KNOWN_BUCKETS for b in buckets)):
        raise ConfigError("buckets must list only: " + ", ".join(KNOWN_BUCKETS))


def _print_json(data):
    print(json.dumps(data, indent=2, ensure_ascii=False))


DUMP_READS = {"usage": "get_usage", "addons": "get_vas_bundles", "extragb": "get_extra_gb"}


def dump(env, which="usage"):
    """Log in, fetch one MySLT reply and print it masked. Returns the exit code."""
    secrets = [env["SLT_USERNAME"], env["SLT_PASSWORD"], env["SLT_SUBSCRIBER_ID"]]
    session = requests.Session()
    try:
        token = slt.login(session, env["SLT_CLIENT_ID"], env["SLT_USERNAME"], env["SLT_PASSWORD"])
        fetch = getattr(slt, DUMP_READS[which])
        data = fetch(session, env["SLT_CLIENT_ID"], token, env["SLT_SUBSCRIBER_ID"])
    except slt.SltError as exc:
        if exc.response is not None:
            # The raw failure response, so it can be saved as a fixture.
            _print_json({"http_status": exc.response["http_status"],
                         "body": slt.mask(exc.response["body"], secrets)})
        print(f"Dump failed: {exc}", file=sys.stderr)
        return 1
    _print_json(slt.mask(data, secrets))
    return 0


def read_usage(env, today):
    """Log in, read UsageSummary and the add-ons list, and parse both.

    A failure of the add-ons list alone is printed and flagged, not raised (Phase 3b D6);
    any other failure raises SltError.
    """
    session = requests.Session()
    token = slt.login(session, env["SLT_CLIENT_ID"], env["SLT_USERNAME"], env["SLT_PASSWORD"])
    data = slt.get_usage(session, env["SLT_CLIENT_ID"], token, env["SLT_SUBSCRIBER_ID"])
    usage = slt.parse(data, today)
    try:
        data = slt.get_vas_bundles(session, env["SLT_CLIENT_ID"], token, env["SLT_SUBSCRIBER_ID"])
        addons = slt.parse_addons(data, today)
    except slt.SltError as exc:
        print(f"Add-ons read failed: {exc}", file=sys.stderr)
        return dataclasses.replace(usage, addons_failed=True)
    return slt.with_addons(usage, addons)


def ping(session, url, path="", body=None):
    """Tell healthchecks.io: GET <url> (alive) or POST <url><path> with text. Never raises.

    One try; a failure prints the error type only, never the URL (it is a secret) (Phase 4 D7, D8).
    """
    try:
        if body is None:
            resp = session.get(url + path, timeout=PING_TIMEOUT)
        else:
            resp = session.post(url + path, data=body.encode(), timeout=PING_TIMEOUT)
    except requests.RequestException as exc:
        print(f"Ping failed: {type(exc).__name__}", file=sys.stderr)
        return
    if not 200 <= resp.status_code < 300:
        print(f"Ping failed: HTTP {resp.status_code}", file=sys.stderr)


def write_report(env, line):
    """Append the run report to the Actions run page when there is one (Phase 4 D11)."""
    path = env.get("GITHUB_STEP_SUMMARY", "").strip()
    if path:
        with open(path, "a", encoding="utf-8") as report:
            report.write(line + "\n")


def run_command(env, args, config_path, state_path, now):
    """One check: read, decide, send each message and save after each delivery (D20).

    A failed MySLT read exits 0 and goes to the health rule (Phase 4 D6).
    """
    try:
        config = load_config(config_path)
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 1
    if now is None:
        now = datetime.now(ZoneInfo(config["timezone"]))
    today = now.astimezone(ZoneInfo(config["timezone"])).date()
    current = state.load(state_path)
    session = requests.Session()
    hc_url = "" if args.dry_run else env.get("HEALTHCHECK_URL", "").strip()
    usage, kind = None, None
    try:
        usage = read_usage(env, today)
    except slt.SltError as exc:
        # Green, not red: the ping goes missing and the health rule alerts (Phase 4 D1, D6).
        print(f"Read failed: {exc}", file=sys.stderr)
        kind = exc.kind
        if hc_url:
            ping(session, hc_url, "/log", messages.read_failed(kind))
        result = rules.read_failed(current, now, config, kind)
    else:
        if hc_url:
            ping(session, hc_url)
        result = rules.run(current, usage, now, config, force_summary=args.now)

    if args.dry_run:
        print("\n---\n".join(step.text for step in result.steps) or "Nothing to send.")
        return 0

    for count, step in enumerate(result.steps):
        try:
            telegram.send(session, env["TELEGRAM_BOT_TOKEN"], env["TELEGRAM_CHAT_ID"], step.text)
        except telegram.TelegramError as exc:
            print(exc, file=sys.stderr)   # unsent messages are rebuilt next run
            write_report(env, messages.run_report(usage, config, count, kind))
            return 1
        state.save(state_path, step.state)
    write_report(env, messages.run_report(usage, config, len(result.steps), kind))
    if not result.steps:
        if result.state != current:
            state.save(state_path, result.state)
        print("Nothing to send.")
    else:
        print(f"Sent {len(result.steps)} message(s).")
    return 0


def build_parser():
    """The command-line options (also read by tests/test_readme.py)."""
    parser = argparse.ArgumentParser(prog="python -m slt_alert.main")
    parser.add_argument("--dump", nargs="?", const="usage", choices=sorted(DUMP_READS),
                        help="print one masked MySLT reply (default: usage) and exit")
    parser.add_argument("--now", action="store_true",
                        help="also send the morning summary now, whatever the time")
    parser.add_argument("--dry-run", action="store_true",
                        help="print messages instead of sending them")
    return parser


def main(argv=(), env_path=DEFAULT_ENV_PATH, environ=None,
         config_path=DEFAULT_CONFIG_PATH, now=None, state_path=DEFAULT_STATE_PATH):
    """Run once. Returns the process exit code. now and the paths are injectable for tests."""
    parser = build_parser()
    args = parser.parse_args(list(argv))
    if args.dump and (args.now or args.dry_run):
        parser.error("--dump cannot be combined with --now or --dry-run")

    if environ is None:
        environ = os.environ
    env = {**load_env(env_path), **environ}  # real environment wins over .env

    slt_only = args.dump or args.dry_run  # nothing goes to Telegram
    missing = require(SLT_REQUIRED_VARS if slt_only else REQUIRED_VARS, env)
    if missing:
        print("Missing required environment variables: " + ", ".join(missing), file=sys.stderr)
        return 1

    if args.dump:
        return dump(env, args.dump)
    return run_command(env, args, config_path, state_path, now)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
