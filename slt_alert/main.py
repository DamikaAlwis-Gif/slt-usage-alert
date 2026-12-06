"""Wiring: load config and env, fetch usage, apply rules, send messages, save state."""

import argparse
import json
import os
import sys
from pathlib import Path

import requests

from slt_alert import slt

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


def _print_json(data):
    print(json.dumps(data, indent=2, ensure_ascii=False))


def dump(env):
    """Log in, fetch usage and print it masked. Returns the exit code."""
    secrets = [env["SLT_USERNAME"], env["SLT_PASSWORD"], env["SLT_SUBSCRIBER_ID"]]
    session = requests.Session()
    try:
        token = slt.login(session, env["SLT_CLIENT_ID"], env["SLT_USERNAME"], env["SLT_PASSWORD"])
        data = slt.get_usage(session, env["SLT_CLIENT_ID"], token, env["SLT_SUBSCRIBER_ID"])
    except slt.SltError as exc:
        if exc.response is not None:
            # The raw failure response, so it can be saved as a fixture.
            _print_json({"http_status": exc.response["http_status"],
                         "body": slt.mask(exc.response["body"], secrets)})
        print(f"Dump failed: {exc}", file=sys.stderr)
        return 1
    _print_json(slt.mask(data, secrets))
    return 0


def main(argv=(), env_path=DEFAULT_ENV_PATH, environ=None):
    """Run once. Returns the process exit code."""
    parser = argparse.ArgumentParser(prog="python -m slt_alert.main")
    parser.add_argument("--dump", action="store_true",
                        help="print the masked MySLT usage JSON and exit")
    args = parser.parse_args(list(argv))

    if environ is None:
        environ = os.environ
    env = {**load_env(env_path), **environ}  # real environment wins over .env

    missing = require(SLT_REQUIRED_VARS if args.dump else REQUIRED_VARS, env)
    if missing:
        print("Missing required environment variables: " + ", ".join(missing), file=sys.stderr)
        return 1

    if args.dump:
        return dump(env)

    print("Config OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
