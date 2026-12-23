"""Reads and writes the pantry JSON file."""

import json
import os
import tempfile
from pathlib import Path

from pantry.inventory import PantryError

ENV_VAR = "PANTRY_FILE"


def data_path():
    """The file to use: $PANTRY_FILE if set, otherwise ~/.pantry.json."""
    override = os.environ.get(ENV_VAR)
    if override:
        return Path(override).expanduser()
    return Path.home() / ".pantry.json"


def load(path):
    """Return the list of batches. A missing file means an empty pantry."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise PantryError(f"cannot read {path}: {exc.strerror}") from None
    try:
        data = json.loads(text)
        items = data["items"]
        if not isinstance(items, list):
            raise ValueError("items is not a list")
        return items
    except (ValueError, KeyError, TypeError) as exc:
        raise PantryError(f"{path} is not a valid pantry file ({exc})") from None


def save(path, items):
    """Write atomically: write a temp file in the same folder, then rename it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".pantry-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"items": items}, handle, indent=2)
            handle.write("\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
