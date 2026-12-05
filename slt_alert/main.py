"""Wiring: load config and env, fetch usage, apply rules, send messages, save state."""

import os
import sys
from pathlib import Path

REQUIRED_VARS = (
    "SLT_USERNAME",
    "SLT_PASSWORD",
    "SLT_SUBSCRIBER_ID",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "SLT_CLIENT_ID",
)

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


def main(env_path=DEFAULT_ENV_PATH, environ=None):
    """Run once. Returns the process exit code."""
    if environ is None:
        environ = os.environ
    env = {**load_env(env_path), **environ}  # real environment wins over .env

    missing = require(REQUIRED_VARS, env)
    if missing:
        print("Missing required environment variables: " + ", ".join(missing), file=sys.stderr)
        return 1

    print("Config OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
