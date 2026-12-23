"""Pure logic for the pantry: batches of food with optional expiry dates.

A batch is a dict: {"name": str, "quantity": int, "expires": "YYYY-MM-DD" or None}.
Functions return new lists and do not touch the disk.
"""

from datetime import date, datetime, timedelta


class PantryError(Exception):
    """A user-facing error; the message is shown as-is."""


def normalize_name(name):
    name = " ".join(name.split()).casefold()
    if not name:
        raise PantryError("food name must not be empty")
    return name


def parse_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise PantryError(f"invalid date {text!r}, expected YYYY-MM-DD") from None


def parse_quantity(text):
    try:
        value = int(text)
    except (TypeError, ValueError):
        raise PantryError(f"quantity must be a whole number, got {text!r}") from None
    if value <= 0:
        raise PantryError(f"quantity must be positive, got {value}")
    return value


def sort_key(batch):
    """Soonest expiry first; undated batches last; ties broken by name."""
    expires = batch["expires"]
    return (expires is None, expires or "", batch["name"])


def sorted_batches(items):
    return sorted(items, key=sort_key)


def is_expired(batch, today):
    """Expired means the expiry date is before today (today itself is still fine)."""
    expires = batch["expires"]
    return expires is not None and parse_date(expires) < today


def add(items, name, quantity, expires=None):
    """Return items with a new batch added. Quantity and expires are validated."""
    quantity = parse_quantity(str(quantity))
    if expires is not None:
        expires = parse_date(expires).isoformat()
    batch = {"name": normalize_name(name), "quantity": quantity, "expires": expires}
    return [*items, batch]


def use(items, name, quantity):
    """Return items with `quantity` taken out, earliest-expiring batch first.

    Raises PantryError and changes nothing if there is not enough stock.
    """
    key = normalize_name(name)
    quantity = parse_quantity(str(quantity))

    matching = sorted((b for b in items if b["name"] == key), key=sort_key)
    total = sum(b["quantity"] for b in matching)
    if total == 0:
        raise PantryError(f"no {key} in the pantry")
    if quantity > total:
        raise PantryError(f"only {total} {key} in the pantry, cannot use {quantity}")

    remaining = quantity
    taken = {}  # id of batch -> new quantity
    for batch in matching:
        if remaining == 0:
            break
        step = min(batch["quantity"], remaining)
        taken[id(batch)] = batch["quantity"] - step
        remaining -= step

    result = []
    for batch in items:
        if id(batch) in taken:
            left = taken[id(batch)]
            if left > 0:
                result.append({**batch, "quantity": left})
        else:
            result.append(batch)
    return result


def known_names(items, known):
    """Every food name the pantry has seen: `known` plus the names in stock, sorted."""
    return sorted(set(known) | {b["name"] for b in items})


def shopping_list(items, known, today, days):
    """Return (out, soon) for a shopping list.

    out:  sorted names of known food with nothing left in stock.
    soon: batches whose expiry date is on or before today + days (this includes
          batches that have already expired), soonest first. Undated batches
          are never included.
    """
    if days < 0:
        raise PantryError(f"days must not be negative, got {days}")
    cutoff = today + timedelta(days=days)
    in_stock = {b["name"] for b in items if b["quantity"] > 0}
    out = [name for name in known_names(items, known) if name not in in_stock]
    soon = [
        b
        for b in sorted_batches(items)
        if b["expires"] is not None and parse_date(b["expires"]) <= cutoff
    ]
    return out, soon
