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
    return load_data(path)[0]


def load_data(path):
    """Return (items, known) from the file.

    `known` lists every food name the pantry has seen, so food that has run out
    is still remembered. Files written before it existed have no `known` key,
    which counts as an empty list. A missing file means an empty pantry.
    """
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return [], []
    except OSError as exc:
        raise PantryError(f"cannot read {path}: {exc.strerror}") from None
    try:
        data = json.loads(text)
        items = data["items"]
        if not isinstance(items, list):
            raise ValueError("items is not a list")
        known = data.get("known", [])
        if not isinstance(known, list) or not all(isinstance(n, str) for n in known):
            raise ValueError("known is not a list of names")
        return items, known
    except (ValueError, KeyError, TypeError) as exc:
        raise PantryError(f"{path} is not a valid pantry file ({exc})") from None


def save(path, items, known=None):
    """Write atomically: write a temp file in the same folder, then rename it.

    `known` is written (sorted, without duplicates) only when it is given.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".pantry-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            data = {"items": items}
            if known is not None:
                data["known"] = sorted(set(known))
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
