"""Command-line interface: `pantry add`, `pantry list`, `pantry use`, `pantry shop`."""

import argparse
import sys
from datetime import date, timedelta

from pantry import inventory, store
from pantry.inventory import PantryError

DEFAULT_SHOP_DAYS = 3


def _quantity(text):
    try:
        return inventory.parse_quantity(text)
    except PantryError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _days(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"days must be a whole number, got {text!r}"
        ) from None
    if value < 0:
        raise argparse.ArgumentTypeError(f"days must not be negative, got {value}")
    return value


def _date(text):
    try:
        inventory.parse_date(text)
    except PantryError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None
    return text


def build_parser():
    parser = argparse.ArgumentParser(
        prog="pantry", description="Track food in the house and when it goes off."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    add_p = sub.add_parser("add", help="record food")
    add_p.add_argument("name")
    add_p.add_argument("quantity", type=_quantity)
    add_p.add_argument("--expires", type=_date, metavar="YYYY-MM-DD", default=None)

    sub.add_parser("list", help="show what there is, soonest to go off first")

    use_p = sub.add_parser("use", help="take some out, earliest-expiring first")
    use_p.add_argument("name")
    use_p.add_argument("quantity", type=_quantity)

    shop_p = sub.add_parser(
        "shop", help="list food that has run out or goes off within a few days"
    )
    shop_p.add_argument(
        "--days",
        type=_days,
        default=DEFAULT_SHOP_DAYS,
        metavar="N",
        help=f"count food that goes off within N days (default {DEFAULT_SHOP_DAYS})",
    )
    return parser


def _format_list(items, today):
    if not items:
        return "The pantry is empty."
    rows = [("NAME", "QTY", "EXPIRES", "STATUS")]
    for batch in inventory.sorted_batches(items):
        expires = batch["expires"] or "-"
        status = "EXPIRED" if inventory.is_expired(batch, today) else ""
        rows.append((batch["name"], str(batch["quantity"]), expires, status))
    widths = [max(len(row[i]) for row in rows) for i in range(4)]
    lines = [
        "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip()
        for row in rows
    ]
    return "\n".join(lines)


def _format_shop(items, known, today, days):
    out, soon = inventory.shopping_list(items, known, today, days)
    if not out and not soon:
        return "Nothing to buy."
    sections = []
    if out:
        sections.append("\n".join(["Run out:", *(f"  {name}" for name in out)]))
    if soon:
        cutoff = (today + timedelta(days=days)).isoformat()
        rows = []
        for batch in soon:
            status = "EXPIRED" if inventory.is_expired(batch, today) else ""
            rows.append((batch["name"], str(batch["quantity"]), batch["expires"], status))
        widths = [max(len(row[i]) for row in rows) for i in range(4)]
        lines = [
            "  "
            + "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip()
            for row in rows
        ]
        sections.append("\n".join([f"Going off by {cutoff}:", *lines]))
    return "\n\n".join(sections)


def run(argv, today=None):
    """Run one command and return its text output. Raises PantryError on failure."""
    args = build_parser().parse_args(argv)
    today = today or date.today()
    path = store.data_path()
    items, known = store.load_data(path)
    known = inventory.known_names(items, known)

    if args.command == "add":
        items = inventory.add(items, args.name, args.quantity, args.expires)
        store.save(path, items, inventory.known_names(items, known))
        return f"Added {args.quantity} {inventory.normalize_name(args.name)}."
    if args.command == "use":
        items = inventory.use(items, args.name, args.quantity)
        store.save(path, items, known)
        return f"Used {args.quantity} {inventory.normalize_name(args.name)}."
    if args.command == "shop":
        return _format_shop(items, known, today, args.days)
    return _format_list(items, today)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        output = run(argv)
    except SystemExit as exc:  # argparse already printed its message
        return exc.code
    except PantryError as exc:
        print(f"pantry: error: {exc}", file=sys.stderr)
        return 1
    print(output)
    return 0
