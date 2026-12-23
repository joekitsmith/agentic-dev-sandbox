"""Command-line interface: `pantry add`, `pantry list`, `pantry use`."""

import argparse
import sys
from datetime import date

from pantry import inventory, store
from pantry.inventory import PantryError


def _quantity(text):
    try:
        return inventory.parse_quantity(text)
    except PantryError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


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


def run(argv, today=None):
    """Run one command and return its text output. Raises PantryError on failure."""
    args = build_parser().parse_args(argv)
    today = today or date.today()
    path = store.data_path()
    items = store.load(path)

    if args.command == "add":
        items = inventory.add(items, args.name, args.quantity, args.expires)
        store.save(path, items)
        return f"Added {args.quantity} {inventory.normalize_name(args.name)}."
    if args.command == "use":
        items = inventory.use(items, args.name, args.quantity)
        store.save(path, items)
        return f"Used {args.quantity} {inventory.normalize_name(args.name)}."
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
