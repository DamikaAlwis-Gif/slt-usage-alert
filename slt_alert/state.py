"""Load and save state.json; a missing file means empty state."""

import json
import os
import sys
from pathlib import Path


def load(path):
    """Return the saved state, or {} if there is none or it cannot be read (D18)."""
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict):
        print("Warning: state.json unreadable, starting fresh", file=sys.stderr)
        return {}
    return data


def save(path, state):
    """Write state atomically: a temp file next to it, then replace."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)
